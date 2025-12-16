"""Quick start script to set up and run StockGenie with multiple stocks.

This script automates the entire setup process.
"""

import subprocess
import sys
from pathlib import Path


def run_command(cmd: list[str], description: str) -> bool:
    """Run a command and report status."""
    print(f"\n{'='*60}")
    print(f"📍 {description}")
    print(f"{'='*60}")
    print(f"Command: {' '.join(cmd)}\n")
    
    try:
        result = subprocess.run(cmd, cwd=Path(__file__).parent)
        if result.returncode != 0:
            print(f"❌ Failed: {description}")
            return False
        print(f"✅ Success: {description}")
        return True
    except Exception as exc:
        print(f"❌ Error running command: {exc}")
        return False


def main():
    print("\n" + "="*60)
    print("🚀 StockGenie Multi-Stock Quick Start")
    print("="*60)
    
    # Check Python version
    if sys.version_info < (3, 10):
        print("❌ Python 3.10+ required")
        return
    
    root = Path(__file__).parent
    
    print("\nThis script will:")
    print("1. Download stock data for multiple symbols")
    print("2. Train the model")
    print("3. Start the API server")
    print("4. Launch the Streamlit dashboard")
    print("\nNote: You may need to run steps 3-4 in separate terminals")
    
    response = input("\nContinue? (y/n): ").lower()
    if response != 'y':
        print("Cancelled.")
        return
    
    # Step 1: Download data
    print("\n" + "="*60)
    print("Step 1: Download Stock Data")
    print("="*60)
    
    num_symbols = input("How many stocks to download? (default 5): ").strip()
    if not num_symbols:
        num_symbols = "5"
    
    symbols_input = input("Enter symbols (comma-separated, or press Enter for defaults): ").strip()
    
    if symbols_input:
        cmd = [
            sys.executable, "-m", "StockGenie.fetch_multiple_stocks",
            "--symbols", symbols_input,
            "--period", "5y"
        ]
    else:
        cmd = [
            sys.executable, "-m", "StockGenie.fetch_multiple_stocks",
            "--period", "5y"
        ]
    
    if not run_command(cmd, "Fetching stock data"):
        return
    
    # Step 2: Train model
    print("\n" + "="*60)
    print("Step 2: Train Model")
    print("="*60)
    
    train_choice = input("Train model now? (y/n): ").lower()
    
    if train_choice == 'y':
        if not run_command(
            [sys.executable, "-m", "StockGenie.train"],
            "Training model"
        ):
            return
    
    # Step 3: API server
    print("\n" + "="*60)
    print("Step 3: API Server")
    print("="*60)
    print("""
To start the API server, run in a NEW TERMINAL:

    uvicorn StockGenie.api.app:app --host 0.0.0.0 --port 8000

Or for development:

    uvicorn StockGenie.api.app:app --host 0.0.0.0 --port 8000 --reload
    """)
    
    input("Press Enter when API server is running (in another terminal)...")
    
    # Step 4: Frontend
    print("\n" + "="*60)
    print("Step 4: Streamlit Dashboard")
    print("="*60)
    print("""
To start the dashboard, run in another NEW TERMINAL:

    streamlit run StockGenie/frontend/app.py

This will open http://localhost:8501 in your browser.
    """)
    
    print("\n✅ Setup complete! Follow the instructions above to start the API and dashboard.")
    print("\n📖 For more details, see: MULTI_STOCK_GUIDE.md")


if __name__ == "__main__":
    main()
