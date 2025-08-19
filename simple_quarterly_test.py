#!/usr/bin/env python3
"""
Simple Quarterly Futures Test
============================
Test quarterly CM futures with proper path setup.
"""

import sys
import os
from pathlib import Path

# Add the binance downloader to Python path
sys.path.insert(0, str(Path("binance-bulk-downloader").absolute()))

try:
    from binance_bulk_downloader.downloader import BinanceBulkDownloader
    print("✅ Successfully imported BinanceBulkDownloader")
except ImportError as e:
    print(f"❌ Import error: {e}")
    exit(1)

def test_quarterly_symbol(symbol):
    """Test a single quarterly symbol."""
    
    print(f"🔍 Testing {symbol}...")
    
    test_dir = Path(f"test_{symbol}")
    test_dir.mkdir(exist_ok=True)
    
    try:
        downloader = BinanceBulkDownloader(
            destination_dir=str(test_dir),
            data_type="klines",
            data_frequency="1h",
            asset="cm",  # coin-margined futures
            symbols=[symbol],
            timeperiod_per_file="daily"
        )
        
        print(f"   ✅ {symbol} - Downloader created successfully")
        
        # Try to run download to see if data exists
        downloader.run_download()
        
        # Check if files were created
        csv_files = list(test_dir.rglob("*.csv"))
        zip_files = list(test_dir.rglob("*.zip"))
        total_files = len(csv_files) + len(zip_files)
        
        # Cleanup
        import shutil
        shutil.rmtree(test_dir)
        
        if total_files > 0:
            print(f"   ✅ {symbol} - {total_files} files downloaded - DATA AVAILABLE!")
            return True
        else:
            print(f"   ❌ {symbol} - No files downloaded")
            return False
            
    except Exception as e:
        # Cleanup
        import shutil
        if test_dir.exists():
            shutil.rmtree(test_dir)
            
        error_msg = str(e).lower()
        if "symbol" in error_msg or "not found" in error_msg:
            print(f"   ❌ {symbol} - Symbol not found")
        else:
            print(f"   ⚠️  {symbol} - Error: {str(e)[:60]}...")
        return False

def main():
    """Test key quarterly symbols."""
    
    print("🎯 QUARTERLY FUTURES DATA TEST")
    print("=" * 50)
    
    # Test key quarterly symbols that should exist
    test_symbols = [
        # Recent expiry contracts
        "BTCUSD_230929",  # Sep 2023
        "BTCUSD_231229",  # Dec 2023
        "BTCUSD_240329",  # Mar 2024
        "BTCUSD_240628",  # Jun 2024
        "ETHUSD_230929",  # Sep 2023
        "ETHUSD_231229",  # Dec 2023
        "ETHUSD_240329",  # Mar 2024
        "ETHUSD_240628"   # Jun 2024
    ]
    
    print(f"📊 Testing {len(test_symbols)} key quarterly contracts")
    
    available_contracts = []
    
    for symbol in test_symbols:
        if test_quarterly_symbol(symbol):
            available_contracts.append(symbol)
    
    print(f"\n📊 RESULTS:")
    print(f"   Tested: {len(test_symbols)}")
    print(f"   Available: {len(available_contracts)}")
    
    if available_contracts:
        print(f"\n✅ QUARTERLY CONTRACTS WITH DATA:")
        for contract in available_contracts:
            print(f"   • {contract}")
        
        print(f"\n🚀 SUCCESS! Quarterly futures data is available!")
        print(f"🎯 Ready to download complete quarterly datasets")
        
    else:
        print(f"\n❌ NO QUARTERLY CONTRACTS HAVE DATA")
        print(f"💡 Quarterly CM futures may not exist or have no volume")

if __name__ == "__main__":
    main()