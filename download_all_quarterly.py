#!/usr/bin/env python3
"""
Download All Quarterly CM Futures - 15 Minute Data
=================================================
Download complete quarterly contract history for term structure analysis.
"""

import sys
from pathlib import Path

# Add the binance downloader to Python path
sys.path.insert(0, str(Path("binance-bulk-downloader").absolute()))

from binance_bulk_downloader.downloader import BinanceBulkDownloader
import time

def download_quarterly_contracts():
    """Download all available quarterly contracts with 15-minute data."""
    
    print("🚀 DOWNLOADING ALL QUARTERLY CM FUTURES")
    print("📊 15-minute data for complete term structure analysis")
    print("=" * 60)
    
    # All quarterly contracts that we confirmed have data
    quarterly_contracts = [
        # BTC Quarterly Contracts
        "BTCUSD_230929", "BTCUSD_231229", "BTCUSD_240329", "BTCUSD_240628",
        "BTCUSD_240927", "BTCUSD_241227",  # Add recent ones
        
        # ETH Quarterly Contracts  
        "ETHUSD_230929", "ETHUSD_231229", "ETHUSD_240329", "ETHUSD_240628",
        "ETHUSD_240927", "ETHUSD_241227",  # Add recent ones
        
        # Test older contracts
        "BTCUSD_230630", "BTCUSD_230331",
        "ETHUSD_230630", "ETHUSD_230331"
    ]
    
    # Create output directory
    output_dir = Path("quarterly_15m_data")
    output_dir.mkdir(exist_ok=True)
    
    print(f"📁 Output directory: {output_dir.absolute()}")
    print(f"📊 Downloading {len(quarterly_contracts)} quarterly contracts")
    print(f"⏰ Frequency: 15-minute data")
    
    successful_downloads = 0
    total_files = 0
    
    for i, symbol in enumerate(quarterly_contracts, 1):
        print(f"\n[{i:2d}/{len(quarterly_contracts)}] Processing {symbol}...")
        
        symbol_dir = output_dir / f"{symbol}_15m"
        symbol_dir.mkdir(exist_ok=True)
        
        try:
            downloader = BinanceBulkDownloader(
                destination_dir=str(symbol_dir),
                data_type="klines",
                data_frequency="15m",  # 15-minute data
                asset="cm",           # coin-margined futures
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
            contract_files = len(csv_files) + len(zip_files)
            
            if contract_files > 0:
                print(f"   ✅ {symbol} - Downloaded {contract_files} files")
                successful_downloads += 1
                total_files += contract_files
                
                # Show date range
                if csv_files:
                    sample_file = csv_files[0]
                    print(f"   📅 Sample: {sample_file.name}")
            else:
                print(f"   ❌ {symbol} - No files downloaded")
                
        except Exception as e:
            print(f"   ❌ {symbol} - Error: {str(e)[:60]}...")
            continue
        
        # Small delay between downloads
        if i < len(quarterly_contracts):
            time.sleep(1)
    
    # Summary
    print(f"\n📊 DOWNLOAD SUMMARY")
    print("=" * 50)
    print(f"✅ Successful downloads: {successful_downloads}/{len(quarterly_contracts)}")
    print(f"📁 Total files downloaded: {total_files:,}")
    print(f"💾 Data location: {output_dir.absolute()}")
    
    if successful_downloads > 0:
        print(f"\n🎯 NEXT STEPS:")
        print("1. ✅ Quarterly contract data acquired")
        print("2. 📊 Create term structure analysis")
        print("3. 📈 Compare quarterly vs perpetual basis")
        print("4. 🔬 Analyze expiry convergence patterns")
        print("5. 📅 Calculate calendar spreads")
        print("6. 🎪 Identify roll yield opportunities")
        
        # Check what we actually got
        print(f"\n📈 DOWNLOADED CONTRACTS:")
        for contract_dir in output_dir.iterdir():
            if contract_dir.is_dir():
                files = list(contract_dir.rglob("*.csv")) + list(contract_dir.rglob("*.zip"))
                if len(files) > 0:
                    print(f"   📊 {contract_dir.name}: {len(files)} files")
    
    return successful_downloads

def main():
    """Main execution."""
    
    print("🎯 QUARTERLY CM FUTURES DOWNLOADER")
    print("🔍 Downloading complete term structure data")
    print("=" * 60)
    
    successful = download_quarterly_contracts()
    
    if successful > 0:
        print(f"\n🎉 SUCCESS: Downloaded {successful} quarterly contracts!")
        print(f"📈 Ready for complete term structure analysis!")
        print(f"🎯 Can now analyze:")
        print(f"   • Front/back month spreads") 
        print(f"   • Expiry convergence trading")
        print(f"   • Term structure momentum")
        print(f"   • Optimal roll timing")
        print(f"   • Contango/backwardation patterns")
    else:
        print(f"\n❌ No quarterly contracts downloaded")

if __name__ == "__main__":
    main()