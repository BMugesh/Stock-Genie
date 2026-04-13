import pandas as pd
from data.data_loader import load_price_dataframe
from data.indicators import add_technical_indicators

# Check enriched CSV + technical indicators combined
df_enriched = load_price_dataframe('data/AAPL_enriched.csv')
print(f'Enriched CSV columns: {len(df_enriched.columns)}')
print(f'Columns: {list(df_enriched.columns)}')
print()

# Add technical indicators to enriched
df_enriched_with_indicators = add_technical_indicators(df_enriched.copy())
print(f'Enriched CSV + technical indicators columns: {len(df_enriched_with_indicators.columns)}')
print(f'Columns: {list(df_enriched_with_indicators.columns)}')
print()

# Check numeric columns
numeric_cols = [c for c in df_enriched_with_indicators.columns if pd.api.types.is_numeric_dtype(df_enriched_with_indicators[c])]
print(f'Numeric columns count: {len(numeric_cols)}')
print(f'Numeric columns: {numeric_cols}')
