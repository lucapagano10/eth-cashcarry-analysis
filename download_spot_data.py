#!/usr/bin/env python3
"""
Download Spot Data for Basis Analysis
====================================
Download BTC and ETH spot data to calculate basis vs quarterly futures.
"""

import sys
from pathlib import Path

# Add the binance downloader to Python path
sys.path.insert(0, str(Path("binance-bulk-downloader").absolute()))

from binance_bulk_downloader.downloader import BinanceBulkDownloader
import time

def download_spot_data():
    """Download spot data for BTC and ETH."""
    
    print("🎯 DOWNLOADING SPOT DATA FOR BASIS ANALYSIS")
    print("📊 15-minute BTC and ETH spot data")
    print("=" * 60)
    
    # Spot symbols for basis analysis
    spot_symbols = [
        "BTCUSDT",  # BTC spot
        "ETHUSDT"   # ETH spot
    ]
    
    # Create output directory
    output_dir = Path("spot_15m_data")
    output_dir.mkdir(exist_ok=True)
    
    print(f"📁 Output directory: {output_dir.absolute()}")
    print(f"📊 Downloading {len(spot_symbols)} spot symbols")
    print(f"⏰ Frequency: 15-minute data")
    
    successful_downloads = 0
    total_files = 0
    
    for i, symbol in enumerate(spot_symbols, 1):
        print(f"\n[{i:2d}/{len(spot_symbols)}] Processing {symbol}...")
        
        symbol_dir = output_dir / f"{symbol}_15m"
        symbol_dir.mkdir(exist_ok=True)
        
        try:
            downloader = BinanceBulkDownloader(
                destination_dir=str(symbol_dir),
                data_type="klines",
                data_frequency="15m",  # 15-minute data
                asset="spot",          # spot data
                symbols=[symbol],
                timeperiod_per_file="daily"
            )
            
            print(f"   📁 Output: {symbol_dir}")
            print(f"   ⬇️  Starting download...")
            
            # Run the download
            downloader.run_download()
            
            # Check results
            csv_files = list(symbol_dir.rglob("*.csv"))
            zip_files = list(symbol_dir.rglob("*.zip"))
            symbol_files = len(csv_files) + len(zip_files)
            
            if symbol_files > 0:
                print(f"   ✅ {symbol} - Downloaded {symbol_files} files")
                successful_downloads += 1
                total_files += symbol_files
                
                # Show sample file
                if csv_files:
                    sample_file = csv_files[0]
                    print(f"   📅 Sample: {sample_file.name}")
            else:
                print(f"   ❌ {symbol} - No files downloaded")
                
        except Exception as e:
            print(f"   ❌ {symbol} - Error: {str(e)[:60]}...")
            continue
        
        # Small delay between downloads
        if i < len(spot_symbols):
            time.sleep(1)
    
    # Summary
    print(f"\n📊 SPOT DOWNLOAD SUMMARY")
    print("=" * 50)
    print(f"✅ Successful downloads: {successful_downloads}/{len(spot_symbols)}")
    print(f"📁 Total files downloaded: {total_files:,}")
    print(f"💾 Data location: {output_dir.absolute()}")
    
    if successful_downloads > 0:
        print(f"\n🎯 SPOT DATA ACQUIRED:")
        for spot_dir in output_dir.iterdir():
            if spot_dir.is_dir():
                files = list(spot_dir.rglob("*.csv")) + list(spot_dir.rglob("*.zip"))
                if len(files) > 0:
                    print(f"   📊 {spot_dir.name}: {len(files)} files")
    
    return successful_downloads

def main():
    """Main execution."""
    
    print("🎯 SPOT DATA DOWNLOADER")
    print("🔍 Downloading spot data for basis analysis")
    print("=" * 60)
    
    successful = download_spot_data()
    
    if successful > 0:
        print(f"\n🎉 SUCCESS: Downloaded {successful} spot datasets!")
        print(f"📈 Ready for spot vs futures basis analysis!")
        print(f"🎯 Can now calculate:")
        print(f"   • Basis spreads (futures - spot)")
        print(f"   • Annualized APR from basis")
        print(f"   • Cash-carry opportunity statistics")
        print(f"   • Contango/backwardation analysis")
        print(f"   • Term structure momentum")
    else:
        print(f"\n❌ No spot data downloaded")

if __name__ == "__main__":
    main()