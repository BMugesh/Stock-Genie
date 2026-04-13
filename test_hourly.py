#!/usr/bin/env python3
"""Test script to debug hourly_predictions endpoint."""

import sys
import os
import traceback
import json

# Ensure we're in the right directory
os.chdir(os.path.dirname(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

try:
    print("[TEST] Starting hourly predictions test...")
    print(f"[TEST] Current directory: {os.getcwd()}")
    print(f"[TEST] Python path: {sys.path[:2]}")
    
    from StockGenie.api.app import app
    print("[TEST] ✓ Successfully imported FastAPI app")
    
    from fastapi.testclient import TestClient
    print("[TEST] ✓ Successfully imported TestClient")
    
    client = TestClient(app)
    print("[TEST] ✓ Created test client")
    
    print("[TEST] Calling GET /hourly_predictions?symbol=AAPL...")
    response = client.get('/hourly_predictions?symbol=AAPL')
    
    print(f"[TEST] Status Code: {response.status_code}")
    
    if response.status_code == 200:
        data = response.json()
        print(f"[TEST] ✓ Success! Got response with {len(data.get('predictions', []))} hourly predictions")
        print(f"[TEST] Response summary:")
        print(f"  - Symbol: {data.get('symbol')}")
        print(f"  - Current Price: ${data.get('current_price'):.2f}")
        print(f"  - Date: {data.get('date')}")
        print(f"  - First Hour Prediction: ${data.get('predictions', [{}])[0].get('predicted_price'):.2f}")
        print("\n[TEST] ✓ HOURLY_PREDICTIONS ENDPOINT IS NOW WORKING!")
    else:
        print(f"[TEST] ✗ Error response: {response.text}")
        print("\n[ERROR DETAILS]")
        if response.status_code == 500:
            try:
                error_data = response.json()
                print(f"Detail: {error_data.get('detail', 'Unknown error')}")
            except:
                print(response.text)
    
except Exception as e:
    print(f"[ERROR] {type(e).__name__}: {e}")
    traceback.print_exc()
    sys.exit(1)

