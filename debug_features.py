import pandas as pd
from data.data_loader import load_price_dataframe
from data.indicators import add_technical_indicators

# Check base CSV
df_base = load_price_dataframe('data/AAPL.csv')
print(f'Base AAPL.csv columns: {len(df_base.columns)}')
print(f'Columns: {list(df_base.columns)}')
print()

# Check enriched CSV
df_enriched = load_price_dataframe('data/AAPL_enriched.csv')
print(f'Enriched AAPL_enriched.csv columns: {len(df_enriched.columns)}')
print(f'Columns: {list(df_enriched.columns)}')
print()

# Check what happens when we add technical indicators to base CSV
df_with_indicators = add_technical_indicators(df_base.copy())
print(f'Base CSV + technical indicators columns: {len(df_with_indicators.columns)}')
print(f'Columns: {list(df_with_indicators.columns)}')
