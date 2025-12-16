"""Streamlit dashboard for StockGenie with hourly predictions and professional charts.

This app displays:
- Professional Google Finance-style candlestick charts
- 24-hour hourly price predictions
- Daily closing rates with OHLC data
- Real-time technical analysis
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests
import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# Add parent directory to sys.path to allow StockGenie imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from StockGenie.utils.config import load_config


cfg = load_config()
frontend_cfg = cfg.frontend
api_url = frontend_cfg.get("api_url", "http://localhost:8000")

st.set_page_config(page_title="StockGenie Pro", layout="wide", initial_sidebar_state="expanded")

st.title("🚀 StockGenie Pro — AI Stock Analysis & Predictions")

st.markdown(
    "Professional stock analysis with real-time predictions, hourly forecasts, and daily closing rates."
)

# ============================================================================
# SIDEBAR: Settings and Configuration
# ============================================================================
with st.sidebar:
    st.subheader("⚙️ Settings")
    
    api_url_input = st.text_input("API URL", value=api_url, key="api_url_input")
    
    # Get available symbols
    try:
        symbols_resp = requests.get(
            f"{api_url_input.rstrip('/')}/supported_symbols",
            timeout=10,
        )
        symbols_resp.raise_for_status()
        available_symbols = symbols_resp.json().get("symbols", ["AAPL"])
    except Exception as exc:
        st.error(f"Cannot fetch available symbols: {exc}")
        available_symbols = ["AAPL", "MSFT", "GOOGL", "TSLA"]
    
    st.write(f"**Available Symbols**: {len(available_symbols)}")
    st.code(", ".join(available_symbols[:20]))
    if len(available_symbols) > 20:
        st.caption(f"... and {len(available_symbols) - 20} more")

# ============================================================================
# MAIN CONTENT: Stock Selection
# ============================================================================

col1, col2, col3 = st.columns([2, 2, 2])

with col1:
    # Get default symbol
    default_symbol = cfg.data.get("symbol", "AAPL")
    if default_symbol not in available_symbols and available_symbols:
        default_symbol = available_symbols[0]
    
    selected_symbol = st.selectbox(
        "📊 Select Stock Symbol",
        options=available_symbols,
        index=available_symbols.index(default_symbol) if default_symbol in available_symbols else 0,
        key="symbol_select"
    )

with col2:
    days_slider = st.slider(
        "📅 Days to Display",
        min_value=7,
        max_value=365,
        value=90,
        step=1,
        key="days_slider"
    )

with col3:
    col_btn1, col_btn2 = st.columns(2)
    with col_btn1:
        prediction_button = st.button("🔮 Predict", type="primary", use_container_width=True)
    with col_btn2:
        hourly_button = st.button("⏰ Hourly", type="secondary", use_container_width=True)

# ============================================================================
# TAB 1: Professional Financial Chart (Google Finance Style)
# ============================================================================

tab1, tab2, tab3 = st.tabs(["📈 Financial Chart", "⏰ Hourly Predictions", "📊 Daily Closing"])

with tab1:
    st.subheader(f"💹 {selected_symbol} - Professional Financial Chart")
    
    try:
        hist_resp = requests.get(
            f"{api_url_input.rstrip('/')}/historical",
            params={"symbol": selected_symbol, "days": days_slider},
            timeout=15,
        )
        hist_resp.raise_for_status()
        hist_data = hist_resp.json()

        if hist_data.get("historical") and len(hist_data["historical"]) > 0:
            df_hist = pd.DataFrame(hist_data["historical"])
            df_hist["date"] = pd.to_datetime(df_hist["date"])
            df_hist = df_hist.sort_values("date")
            
            # Create professional candlestick chart (Google Finance style)
            fig = make_subplots(
                rows=2, cols=1,
                shared_xaxes=True,
                vertical_spacing=0.08,
                row_heights=[0.75, 0.25],
                specs=[[{"secondary_y": False}], [{"secondary_y": False}]]
            )
            
            # Add candlestick visualization
            fig.add_trace(
                go.Candlestick(
                    x=df_hist["date"],
                    open=df_hist["high"] * 0.98 if "open" not in df_hist.columns else df_hist["close"],
                    high=df_hist["high"],
                    low=df_hist["low"],
                    close=df_hist["close"],
                    name="Price",
                    increasing_line_color='#26a65b',
                    decreasing_line_color='#e74c3c',
                ),
                row=1, col=1
            )
            
            # Add volume chart
            fig.add_trace(
                go.Bar(
                    x=df_hist["date"],
                    y=df_hist["volume"],
                    name='Volume',
                    marker=dict(color='rgba(100, 150, 200, 0.5)'),
                    showlegend=True,
                ),
                row=2, col=1
            )
            
            fig.update_layout(
                title_text=f"<b>{selected_symbol}</b> - {days_slider} Days | Professional Trading Chart",
                hovermode='x unified',
                height=700,
                template='plotly_dark',
                xaxis_rangeslider_visible=False,
            )
            
            fig.update_yaxes(title_text="<b>Price ($)</b>", row=1, col=1)
            fig.update_yaxes(title_text="<b>Volume</b>", row=2, col=1)
            fig.update_xaxes(title_text="<b>Date</b>", row=2, col=1)
            
            st.plotly_chart(fig, use_container_width=True)
            
            # Display key statistics in metric format (Google Finance style)
            st.markdown("---")
            col_stat1, col_stat2, col_stat3, col_stat4, col_stat5 = st.columns(5)
            
            latest_close = df_hist["close"].iloc[-1]
            earliest_close = df_hist["close"].iloc[0]
            high_price = df_hist["high"].max()
            low_price = df_hist["low"].min()
            change = latest_close - earliest_close
            pct_change = (change / earliest_close * 100) if earliest_close != 0 else 0.0
            
            with col_stat1:
                st.metric("💰 Current Price", f"${latest_close:.2f}", f"{pct_change:+.2f}%")
            
            with col_stat2:
                st.metric("📈 High", f"${high_price:.2f}")
            
            with col_stat3:
                st.metric("📉 Low", f"${low_price:.2f}")
            
            with col_stat4:
                volatility = df_hist["close"].std()
                st.metric("📊 Volatility", f"${volatility:.2f}")
            
            with col_stat5:
                total_volume = df_hist["volume"].sum()
                st.metric("💧 Volume", f"{total_volume:,.0f}")
            
        else:
            st.warning(f"No historical data available for {selected_symbol}.")
    except Exception as exc:
        st.error(f"Failed to fetch chart data: {exc}")

# ============================================================================
# TAB 2: Hourly Predictions
# ============================================================================

with tab2:
    st.subheader(f"⏰ Hourly Price Predictions for {selected_symbol} (Next 24 Hours)")
    
    if hourly_button or st.session_state.get(f"hourly_{selected_symbol}", False):
        with st.spinner(f"🔄 Generating hourly predictions for {selected_symbol}..."):
            try:
                hourly_resp = requests.get(
                    f"{api_url_input.rstrip('/')}/hourly_predictions",
                    params={"symbol": selected_symbol},
                    timeout=30,
                )
                hourly_resp.raise_for_status()
                hourly_data = hourly_resp.json()
                
                st.session_state[f"hourly_{selected_symbol}"] = True
                
                # Display current price
                current_price = hourly_data.get("current_price", 0.0)
                col_h1, col_h2 = st.columns([1, 1])
                
                with col_h1:
                    st.metric("Current Price", f"${current_price:.2f}")
                
                with col_h2:
                    st.metric("Generated", hourly_data.get("date", "N/A"))
                
                # Create hourly prediction chart
                predictions = hourly_data.get("predictions", [])
                df_hourly = pd.DataFrame(predictions)
                
                fig_hourly = go.Figure()
                
                fig_hourly.add_trace(
                    go.Scatter(
                        x=df_hourly["hour"],
                        y=df_hourly["predicted_price"],
                        mode='lines+markers',
                        name='Predicted Price',
                        line=dict(color='#3498db', width=3),
                        marker=dict(size=8),
                        fill='tozeroy',
                        fillcolor='rgba(52, 152, 219, 0.2)',
                    )
                )
                
                fig_hourly.update_layout(
                    title="<b>24-Hour Price Forecast</b>",
                    xaxis_title="<b>Hour</b>",
                    yaxis_title="<b>Predicted Price ($)</b>",
                    hovermode='x unified',
                    height=500,
                    template='plotly_dark',
                )
                
                st.plotly_chart(fig_hourly, use_container_width=True)
                
                # Display hourly predictions table
                st.markdown("**Hourly Prediction Details:**")
                
                table_data = []
                for pred in predictions:
                    trend_emoji = "📈" if pred["trend"] == "UP" else "📉"
                    table_data.append({
                        "Hour": f"{pred['hour']}:00",
                        "Predicted Price": f"${pred['predicted_price']:.2f}",
                        "Trend": f"{trend_emoji} {pred['trend']}",
                        "Confidence": f"{pred['confidence']*100:.1f}%",
                    })
                
                df_table = pd.DataFrame(table_data)
                st.dataframe(df_table, use_container_width=True, hide_index=True)
                
                # Raw response
                with st.expander("📄 Raw API Response"):
                    st.json(hourly_data)
            
            except Exception as exc:
                st.error(f"❌ Failed to get hourly predictions: {exc}")
    else:
        st.info("👆 Click the '⏰ Hourly' button to generate 24-hour predictions.")

# ============================================================================
# TAB 3: Daily Closing Rates
# ============================================================================

with tab3:
    st.subheader(f"📊 Daily Closing Rates for {selected_symbol}")
    
    try:
        daily_resp = requests.get(
            f"{api_url_input.rstrip('/')}/daily_closing",
            params={"symbol": selected_symbol, "days": days_slider},
            timeout=15,
        )
        daily_resp.raise_for_status()
        daily_data = daily_resp.json()
        
        if daily_data.get("daily_data") and len(daily_data["daily_data"]) > 0:
            daily_records = daily_data.get("daily_data", [])
            df_daily = pd.DataFrame(daily_records)
            
            # Display as table with formatting
            st.markdown("**Daily OHLC Data:**")
            
            display_df = df_daily.copy()
            display_df["opening"] = display_df["opening"].apply(lambda x: f"${x:.2f}")
            display_df["high"] = display_df["high"].apply(lambda x: f"${x:.2f}")
            display_df["low"] = display_df["low"].apply(lambda x: f"${x:.2f}")
            display_df["closing"] = display_df["closing"].apply(lambda x: f"${x:.2f}")
            display_df["volume"] = display_df["volume"].apply(lambda x: f"{x:,.0f}")
            display_df = display_df.rename(columns={
                "date": "Date",
                "opening": "Open",
                "high": "High",
                "low": "Low",
                "closing": "Close",
                "volume": "Volume"
            })
            
            st.dataframe(display_df, use_container_width=True, hide_index=True)
            
            # Create daily closing chart
            fig_daily = go.Figure()
            
            fig_daily.add_trace(
                go.Scatter(
                    x=df_daily["date"],
                    y=df_daily["closing"],
                    mode='lines',
                    name='Closing Price',
                    line=dict(color='#2ecc71', width=2),
                    fill='tozeroy',
                    fillcolor='rgba(46, 204, 113, 0.2)',
                )
            )
            
            fig_daily.update_layout(
                title=f"<b>{selected_symbol} Daily Closing Prices</b>",
                xaxis_title="<b>Date</b>",
                yaxis_title="<b>Closing Price ($)</b>",
                hovermode='x unified',
                height=500,
                template='plotly_dark',
            )
            
            st.plotly_chart(fig_daily, use_container_width=True)
            
            # Statistics
            st.markdown("---")
            col_d1, col_d2, col_d3, col_d4 = st.columns(4)
            
            with col_d1:
                avg_close = df_daily["closing"].mean()
                st.metric("Average Closing", f"${avg_close:.2f}")
            
            with col_d2:
                max_close = df_daily["closing"].max()
                st.metric("Highest Close", f"${max_close:.2f}")
            
            with col_d3:
                min_close = df_daily["closing"].min()
                st.metric("Lowest Close", f"${min_close:.2f}")
            
            with col_d4:
                total_vol = df_daily["volume"].sum()
                st.metric("Total Volume", f"{total_vol:,.0f}")
        
        else:
            st.warning(f"No daily closing data available for {selected_symbol}.")
    
    except Exception as exc:
        st.error(f"Failed to fetch daily closing data: {exc}")

# ============================================================================
# FOOTER
# ============================================================================

st.markdown("---")
st.markdown("""
### 🏗️ StockGenie Pro v2.1 - New Features

**What's Included:**
- 📈 **Professional Google Finance-style candlestick charts** with volume data
- ⏰ **24-hour hourly price predictions** with confidence scores
- 📊 **Daily closing rates** with complete OHLC data
- 🔍 **Real-time technical analysis** and volatility metrics
- 💡 **Trend indicators** for every hour and day

**AI Architecture:**
- **DNN Feature Extractor** → Processes 28+ technical indicators
- **LSTM/GRU Temporal Encoder** → Captures multi-day price patterns
- **Advanced Fusion Head** → Multi-output predictions (price, trend, confidence)

**Disclaimer:** Predictions are for educational purposes only. Not financial advice. Always conduct independent research.
""")
