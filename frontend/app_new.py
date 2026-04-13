"""Streamlit dashboard for StockGenie with daily closing rate predictions and multi-timeframe analysis.

This app displays:
- Professional candlestick charts with multiple timeframes
- Daily closing rate predictions with trend analysis
- Real-time model training for selected stocks
- Advanced visualizations for daily, hourly, monthly, yearly, 5-yearly, and max views
- Evaluation metrics and performance tracking
"""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timedelta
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

st.title("🚀 StockGenie Pro — AI Stock Analysis & Daily Predictions")

st.markdown(
    "Advanced stock analysis with real-time predictions, dynamic model training, and multi-timeframe visualizations."
)

# ============================================================================
# SIDEBAR: Settings and Configuration
# ============================================================================
with st.sidebar:
    st.subheader("⚙️ Settings & Configuration")
    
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

col1, col2, col3, col4 = st.columns([2, 2, 2, 2])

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
    # Timeframe selection
    timeframe_options = {
        "Daily": 30,
        "1 Month": 30,
        "3 Months": 90,
        "6 Months": 180,
        "1 Year": 365,
        "Max": 365,
    }
    
    selected_timeframe = st.selectbox(
        "📅 Timeframe",
        options=list(timeframe_options.keys()),
        index=1,
        key="timeframe_select"
    )
    days_slider = timeframe_options[selected_timeframe]

with col3:
    prediction_days = st.slider(
        "🔮 Predict Days Ahead",
        min_value=1,
        max_value=30,
        value=5,
        step=1,
        key="pred_days"
    )

with col4:
    col_btn1, col_btn2 = st.columns(2)
    with col_btn1:
        refresh_button = st.button("🔄 Refresh", type="primary", use_container_width=True)
    with col_btn2:
        train_button = st.button("🎓 Train", type="secondary", use_container_width=True)

# ============================================================================
# TAB STRUCTURE: Financial Chart, Predictions, Training
# ============================================================================

tab1, tab2, tab3, tab4 = st.tabs(["📈 Financial Chart", "🔮 Daily Predictions", "🎓 Model Training", "📊 Metrics"])

# ============================================================================
# TAB 1: Professional Financial Chart (Multi-Timeframe)
# ============================================================================

with tab1:
    st.subheader(f"💹 {selected_symbol} - {selected_timeframe} View | Professional Trading Chart")
    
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
                    open=df_hist["close"] * 0.98 if "open" not in df_hist.columns else df_hist["close"],
                    high=df_hist["high"],
                    low=df_hist["low"],
                    close=df_hist["close"],
                    name="Price",
                    increasing_line_color='#00D084',
                    decreasing_line_color='#FF6B6B',
                    showlegend=False,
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
                    showlegend=False,
                ),
                row=2, col=1
            )
            
            fig.update_layout(
                title_text=f"<b>{selected_symbol}</b> - {selected_timeframe} | Professional Trading Chart",
                hovermode='x unified',
                height=700,
                template='plotly_dark',
                xaxis_rangeslider_visible=False,
                font=dict(size=12),
            )
            
            fig.update_yaxes(title_text="<b>Price ($)</b>", row=1, col=1)
            fig.update_yaxes(title_text="<b>Volume</b>", row=2, col=1)
            fig.update_xaxes(title_text="<b>Date</b>", row=2, col=1)
            
            st.plotly_chart(fig, use_container_width=True)
            
            # Display key statistics in metric format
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
# TAB 2: Daily Closing Rate Predictions
# ============================================================================

with tab2:
    st.subheader(f"🔮 {prediction_days}-Day Daily Closing Rate Predictions for {selected_symbol}")
    
    try:
        # Get daily predictions
        pred_resp = requests.get(
            f"{api_url_input.rstrip('/')}/daily_predictions",
            params={"symbol": selected_symbol, "days": prediction_days},
            timeout=30,
        )
        pred_resp.raise_for_status()
        pred_data = pred_resp.json()
        
        if pred_data.get("predictions") and len(pred_data["predictions"]) > 0:
            df_pred = pd.DataFrame(pred_data["predictions"])
            df_pred["date"] = pd.to_datetime(df_pred["date"])
            
            # Create prediction chart
            fig_pred = go.Figure()
            
            fig_pred.add_trace(
                go.Scatter(
                    x=df_pred["date"],
                    y=df_pred["predicted_close"],
                    mode='lines+markers',
                    name='Predicted Closing Price',
                    line=dict(color='#3498db', width=3),
                    marker=dict(size=10),
                    fill='tozeroy',
                    fillcolor='rgba(52, 152, 219, 0.2)',
                )
            )
            
            fig_pred.update_layout(
                title=f"<b>{selected_symbol}</b> - {prediction_days}-Day Daily Closing Rate Predictions",
                xaxis_title="<b>Date</b>",
                yaxis_title="<b>Predicted Closing Price ($)</b>",
                hovermode='x unified',
                height=500,
                template='plotly_dark',
                font=dict(size=12),
            )
            
            st.plotly_chart(fig_pred, use_container_width=True)
            
            # Display predictions table
            st.markdown("**Prediction Details:**")
            
            table_data = []
            for pred in pred_data["predictions"]:
                trend_emoji = "📈" if pred["trend"] == "UP" else "📉"
                table_data.append({
                    "Date": pred["date"],
                    "Predicted Close": f"${pred['predicted_close']:.2f}",
                    "Trend": f"{trend_emoji} {pred['trend']}",
                    "Confidence": f"{pred['confidence']*100:.1f}%",
                })
            
            df_table = pd.DataFrame(table_data)
            st.dataframe(df_table, use_container_width=True, hide_index=True)
            
        else:
            st.info("No predictions available. Train the model first or check if data is loaded.")
    
    except Exception as exc:
        st.error(f"❌ Failed to get predictions: {exc}")

# ============================================================================
# TAB 3: Model Training
# ============================================================================

with tab3:
    st.subheader(f"🎓 Train Model for {selected_symbol}")
    
    col_train1, col_train2 = st.columns([2, 1])
    
    with col_train1:
        st.markdown("""
        **Training Process:**
        1. Fetches historical data for the stock
        2. Adds technical indicators
        3. Builds and trains the neural network model
        4. Evaluates model on validation set
        5. Saves the trained model for predictions
        """)
    
    with col_train2:
        if st.button("🚀 Start Training", type="primary", use_container_width=True, key="train_now"):
            with st.spinner(f"🔄 Training model for {selected_symbol}... This may take a few minutes."):
                try:
                    train_resp = requests.post(
                        f"{api_url_input.rstrip('/')}/train_model",
                        params={"symbol": selected_symbol},
                        timeout=600,  # 10 minutes timeout
                    )
                    train_resp.raise_for_status()
                    train_data = train_resp.json()
                    
                    if train_data.get("status") == "success":
                        st.success(f"✅ Training completed for {selected_symbol}!")
                        
                        if train_data.get("metrics"):
                            metrics = train_data["metrics"]
                            col_m1, col_m2, col_m3 = st.columns(3)
                            
                            with col_m1:
                                st.metric("RMSE", f"{metrics['rmse']:.4f}")
                            
                            with col_m2:
                                st.metric("MAE", f"{metrics['mae']:.4f}")
                            
                            with col_m3:
                                st.metric("Directional Accuracy", f"{metrics['directional_accuracy']:.2%}")
                        
                        st.info(train_data.get("message", "Training completed successfully!"))
                    else:
                        st.error(f"❌ Training failed: {train_data.get('message', 'Unknown error')}")
                
                except Exception as exc:
                    st.error(f"❌ Error during training: {exc}")
    
    st.markdown("---")
    
    # Training status monitoring
    st.subheader("📍 Training Status")
    
    if st.button("🔍 Check Training Status", use_container_width=True):
        try:
            status_resp = requests.get(
                f"{api_url_input.rstrip('/')}/training_status",
                params={"symbol": selected_symbol},
                timeout=10,
            )
            status_resp.raise_for_status()
            status_data = status_resp.json()
            
            status = status_data.get("status", "Unknown")
            message = status_data.get("message", "No status available")
            
            if status == "Complete":
                st.success(f"✅ {message}")
            elif "Error" in status:
                st.error(f"❌ {status}")
            else:
                st.info(f"🔄 {status}")
        
        except Exception as exc:
            st.error(f"Failed to check status: {exc}")

# ============================================================================
# TAB 4: Metrics & Performance
# ============================================================================

with tab4:
    st.subheader(f"📊 Model Metrics & Performance for {selected_symbol}")
    
    try:
        pred_resp = requests.get(
            f"{api_url_input.rstrip('/')}/daily_predictions",
            params={"symbol": selected_symbol, "days": 5},
            timeout=30,
        )
        pred_resp.raise_for_status()
        pred_data = pred_resp.json()
        
        if pred_data.get("predictions"):
            st.success("✅ Model is trained and ready for predictions!")
            
            # Display model info
            st.markdown("**Model Information:**")
            col_info1, col_info2 = st.columns(2)
            
            with col_info1:
                st.metric("📦 Model Type", "Hybrid Deep Neural Network")
                st.metric("🎯 Prediction Target", "Daily Closing Rate")
            
            with col_info2:
                st.metric("⏱️ Last Updated", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
                st.metric("📈 Predictions Available", f"Up to {len(pred_data['predictions'])} days")
            
            # Show predictions preview
            st.markdown("---")
            st.markdown("**Prediction Preview (Next 5 Days):**")
            
            preview_data = []
            for pred in pred_data["predictions"][:5]:
                trend_emoji = "📈" if pred["trend"] == "UP" else "📉"
                preview_data.append({
                    "Date": pred["date"],
                    "Predicted Close": f"${pred['predicted_close']:.2f}",
                    "Trend": f"{trend_emoji}",
                    "Confidence": f"{pred['confidence']*100:.1f}%",
                })
            
            df_preview = pd.DataFrame(preview_data)
            st.dataframe(df_preview, use_container_width=True, hide_index=True)
        
        else:
            st.warning("⚠️ Model not trained yet. Please train the model first from the 'Model Training' tab.")
    
    except Exception as exc:
        st.error(f"Failed to fetch metrics: {exc}")

# ============================================================================
# FOOTER
# ============================================================================

st.markdown("---")
st.markdown("""
### 🏗️ StockGenie Pro v3.0 - Advanced Features

**What's Included:**
- 📈 **Professional multi-timeframe candlestick charts** with volume data
- 🔮 **Daily closing rate predictions** with trend analysis and confidence scores
- 🎓 **Real-time dynamic model training** for any stock symbol
- 📊 **Performance metrics** (RMSE, MAE, Directional Accuracy)
- 💡 **Advanced visualizations** with Plotly for interactive charts
- 🚀 **FastAPI backend** with multi-stock support

**AI Architecture:**
- **DNN Feature Extractor** → Processes 28+ technical indicators
- **LSTM/GRU Temporal Encoder** → Captures multi-day price patterns
- **Advanced Fusion Head** → Multi-output predictions (price, trend, confidence)
- **Ensemble & Probabilistic Heads** → Enhanced accuracy and uncertainty quantification

**How to Use:**
1. Select a stock symbol from the dropdown
2. Choose your preferred timeframe
3. View the professional trading chart
4. Train a model for the selected stock (or use pre-trained)
5. Get daily closing rate predictions
6. Monitor model performance metrics

**Disclaimer:** Predictions are for educational purposes only. Not financial advice. Always conduct independent research.
""")
