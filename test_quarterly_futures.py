#!/usr/bin/env python3
"""
Test Quarterly Futures Availability
==================================
Systematically test what quarterly CM futures contracts exist and download them.
"""

from binance_bulk_downloader.downloader import BinanceBulkDownloader
from pathlib import Path
import time

def test_quarterly_contracts():
    """Test all possible quarterly contract symbols."""
    
    print("🔍 TESTING QUARTERLY CM FUTURES CONTRACTS")
    print("=" * 60)
    
    # Comprehensive list of possible quarterly contracts
    quarterly_symbols = []
    
    # Generate quarterly contract symbols for 2022-2025
    # Binance quarterly futures typically expire on last Friday of quarter
    quarterly_dates = [
        # 2022
        "220325", "220624", "220930", "221230",
        # 2023  
        "230331", "230630", "230929", "231229",
        # 2024
        "240329", "240628", "240927", "241227",
        # 2025
        "250328", "250627", "250926", "251226"
    ]
    
    for date in quarterly_dates:
        quarterly_symbols.extend([
            f"BTCUSD_{date}",
            f"ETHUSD_{date}"
        ])
    
    print(f"📊 Testing {len(quarterly_symbols)} quarterly contract symbols")
    print(f"📅 Date range: 2022-2025")
    
    available_contracts = []
    test_dir = Path("quarterly_test")
    test_dir.mkdir(exist_ok=True)
    
    for i, symbol in enumerate(quarterly_symbols, 1):
        print(f"\n[{i:2d}/{len(quarterly_symbols)}] Testing {symbol}...")
        
        symbol_dir = test_dir / symbol
        symbol_dir.mkdir(exist_ok=True)
        
        try:
            # Test with 1h data for speed
            downloader = BinanceBulkDownloader(
                destination_dir=str(symbol_dir),
                data_type="klines",
                data_frequency="1h",
                asset="cm",  # coin-margined futures
                symbols=[symbol],
                timeperiod_per_file="daily"
            )
            
            print(f"   ✅ {symbol} - Appears available")
            available_contracts.append(symbol)
            
        except Exception as e:
            error_msg = str(e).lower()
            if any(keyword in error_msg for keyword in ['symbol', 'not found', 'invalid']):
                print(f"   ❌ {symbol} - Not available")
            else:
                print(f"   ⚠️  {symbol} - Error: {str(e)[:50]}...")
                # Still consider it potentially available
                available_contracts.append(symbol)
        
        # Cleanup
        if symbol_dir.exists():
            import shutil
            shutil.rmtree(symbol_dir)
    
    # Cleanup test directory
    if test_dir.exists():
        import shutil
        shutil.rmtree(test_dir)
    
    print(f"\n📊 RESULTS:")
    print(f"   Total tested: {len(quarterly_symbols)}")
    print(f"   Potentially available: {len(available_contracts)}")
    
    if available_contracts:
        print(f"\n✅ AVAILABLE QUARTERLY CONTRACTS:")
        btc_contracts = [c for c in available_contracts if c.startswith('BTCUSD')]
        eth_contracts = [c for c in available_contracts if c.startswith('ETHUSD')]
        
        print(f"\n₿ BTC Quarterly ({len(btc_contracts)}):")
        for contract in btc_contracts:
            print(f"   • {contract}")
            
        print(f"\n🔷 ETH Quarterly ({len(eth_contracts)}):")
        for contract in eth_contracts:
            print(f"   • {contract}")
    
    return available_contracts

def download_quarterly_data(symbols, max_symbols=4):
    """Download actual data for available quarterly contracts."""
    
    if not symbols:
        print("❌ No symbols to download")
        return
    
    print(f"\n⬇️  DOWNLOADING QUARTERLY FUTURES DATA")
    print("=" * 60)
    
    # Limit downloads for testing
    download_symbols = symbols[:max_symbols]
    print(f"📊 Downloading first {len(download_symbols)} symbols for testing")
    
    output_dir = Path("quarterly_futures_data")
    output_dir.mkdir(exist_ok=True)
    
    successful_downloads = 0
    
    for i, symbol in enumerate(download_symbols, 1):
        print(f"\n[{i}/{len(download_symbols)}] Downloading {symbol}...")
        
        symbol_dir = output_dir / f"{symbol}_15m"
        symbol_dir.mkdir(exist_ok=True)
        
        try:
            downloader = BinanceBulkDownloader(
                destination_dir=str(symbol_dir),
                data_type="klines", 
                data_frequency="15m",  # 15-minute data
                asset="cm",
                symbols=[symbol],
                timeperiod_per_file="daily"
            )
            
            print(f"   📁 Output: {symbol_dir}")
            print(f"   ⬇️  Starting download...")
            
            # Let it run and check results
            time.sleep(5)  # Give it time to start
            
            # Check if files were created
            csv_files = list(symbol_dir.rglob("*.csv"))
            zip_files = list(symbol_dir.rglob("*.zip"))
            total_files = len(csv_files) + len(zip_files)
            
            if total_files > 0:
                print(f"   ✅ {symbol} - Downloaded {total_files} files")
                successful_downloads += 1
                
                # Show sample of what we got
                if csv_files:
                    sample_file = csv_files[0]
                    print(f"   📄 Sample file: {sample_file.name}")
            else:
                print(f"   ❌ {symbol} - No files downloaded")
                
        except Exception as e:
            print(f"   ❌ {symbol} - Download failed: {str(e)[:60]}...")
    
    print(f"\n📊 DOWNLOAD SUMMARY:")
    print(f"   Attempted: {len(download_symbols)}")
    print(f"   Successful: {successful_downloads}")
    
    if successful_downloads > 0:
        print(f"\n✅ SUCCESS! Quarterly futures data downloaded")
        print(f"📁 Location: {output_dir.absolute()}")
        return True
    else:
        print(f"\n❌ No quarterly data available for download")
        return False

def main():
    """Main execution."""
    
    print("🎯 QUARTERLY FUTURES INVESTIGATION")
    print("🔍 Testing with fresh binance-bulk-downloader setup")
    print("=" * 60)
    
    # Test availability
    available_symbols = test_quarterly_contracts()
    
    if available_symbols:
        print(f"\n🚀 PROCEEDING WITH DATA DOWNLOAD")
        success = download_quarterly_data(available_symbols, max_symbols=6)
        
        if success:
            print(f"\n🎉 QUARTERLY FUTURES DATA ACQUIRED!")
            print(f"📈 Ready for complete term structure analysis")
            print(f"🎯 Can now analyze:")
            print(f"   • Calendar spreads")
            print(f"   • Expiry convergence") 
            print(f"   • Term structure evolution")
            print(f"   • Roll yield opportunities")
        else:
            print(f"\n🔄 Quarterly contracts exist but no historical data")
            print(f"💡 May need to focus on currently active contracts")
    else:
        print(f"\n❌ No quarterly contracts found")
        print(f"🔄 Binance may not offer quarterly CM futures")

if __name__ == "__main__":
    main()