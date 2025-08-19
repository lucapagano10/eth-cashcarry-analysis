#!/usr/bin/env python3
"""
Download Recent BTC Spot Data
=============================
Download recent BTC spot data to overlap with futures contracts.
"""

import sys
from pathlib import Path

# Add the binance downloader to Python path
sys.path.insert(0, str(Path("binance-bulk-downloader").absolute()))

from binance_bulk_downloader.downloader import BinanceBulkDownloader

def download_recent_btc():
    """Download recent BTC spot data."""
    
    print("⚡ DOWNLOADING RECENT BTC SPOT DATA")
    print("📊 To ensure overlap with quarterly futures")
    
    # Create specific directory for recent data
    output_dir = Path("spot_15m_data/BTCUSDT_15m_recent")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    try:
        # Download with specific date range (recent data)
        downloader = BinanceBulkDownloader(
            destination_dir=str(output_dir),
            data_type="klines",
            data_frequency="15m",
            asset="spot",
            symbols=["BTCUSDT"],
            timeperiod_per_file="daily",
            date_start="2023-01-01",  # Start from 2023 to overlap with futures
            date_end=None  # Current date
        )
        
        print(f"📁 Downloading to: {output_dir}")
        print("📅 Date range: 2023-01-01 to present")
        
        downloader.run_download()
        
        # Check results
        csv_files = list(output_dir.rglob("*.csv"))
        print(f"✅ Downloaded {len(csv_files)} recent BTC files")
        
        return len(csv_files) > 0
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

if __name__ == "__main__":
    success = download_recent_btc()
    if success:
        print("🎉 Recent BTC data download complete")
        print("✅ Ready for BTC basis analysis")
    else:
        print("❌ Download failed")