import pandas as pd
import numpy as np
from data.data_loader import generate_synthetic_price_dataframe, train_val_test_split
from data.indicators import add_technical_indicators
from data.sequence_builder import build_sequences

def test_synthetic_data_generation():
    df = generate_synthetic_price_dataframe(n_days=100)
    assert isinstance(df, pd.DataFrame)
    assert len(df) == 100
    assert "Close" in df.columns
    assert "Open" in df.columns

def test_indicators():
    df = generate_synthetic_price_dataframe(n_days=50)
    df_with_indicators = add_technical_indicators(df)
    assert "SMA_20" in df_with_indicators.columns
    assert "RSI_14" in df_with_indicators.columns
    assert "MACD" in df_with_indicators.columns

def test_sequence_builder():
    df = generate_synthetic_price_dataframe(n_days=50)
    df = add_technical_indicators(df)
    
    numeric_cols = [c for c in df.columns if np.issubdtype(df[c].dtype, np.number)]
    feature_columns = tuple(numeric_cols)
    
    X, y_price, y_trend = build_sequences(
        df,
        feature_columns=feature_columns,
        window_size=10,
        forecast_horizon=1
    )
    
    assert X.ndim == 3
    assert X.shape[1] == 10
    assert len(X) == len(y_price) == len(y_trend)
