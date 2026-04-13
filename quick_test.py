from data.data_loader import load_price_dataframe
from data.indicators import add_technical_indicators
import numpy as np

df = load_price_dataframe('data/AAPL_enriched.csv')
df = add_technical_indicators(df)
numeric_cols = [c for c in df.columns if np.issubdtype(df[c].dtype, np.number)]
print(f"Feature count: {len(numeric_cols)}")
print(f"Features: {numeric_cols}")
