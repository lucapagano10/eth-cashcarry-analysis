#!/usr/bin/env python3
"""
Quick ETH Spot Download
======================
Download ETH spot data for basis analysis.
"""

import sys
from pathlib import Path

# Add the binance downloader to Python path
sys.path.insert(0, str(Path("binance-bulk-downloader").absolute()))

from binance_bulk_downloader.downloader import BinanceBulkDownloader

def download_eth_spot():
    """Quick ETH spot download."""
    
    print("⚡ QUICK ETH SPOT DOWNLOAD")
    
    output_dir = Path("spot_15m_data/ETHUSDT_15m")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    try:
        downloader = BinanceBulkDownloader(
            destination_dir=str(output_dir),
            data_type="klines",
            data_frequency="15m",
            asset="spot",
            symbols=["ETHUSDT"],
            timeperiod_per_file="daily"
        )
        
        print(f"📁 Downloading to: {output_dir}")
        downloader.run_download()
        
        # Check results
        csv_files = list(output_dir.rglob("*.csv"))
        print(f"✅ Downloaded {len(csv_files)} ETH spot files")
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    download_eth_spot()