import sys
sys.path.insert(0, 'f:/BALA-PRO/AI-DS-Pro/stockgenie/StockGenie')

from api.app import get_hourly_predictions
import asyncio

# Try to get hourly predictions
try:
    result = asyncio.run(get_hourly_predictions(symbol="AAPL"))
    print(result)
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
