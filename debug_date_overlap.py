#!/usr/bin/env python3
"""
Debug date overlap between spot and futures data
"""

import pandas as pd
from pathlib import Path
from datetime import datetime

def check_date_ranges():
    """Check date ranges for spot and futures"""
    
    # Check spot dates
    spot_path = Path("spot_15m_data/ETHUSDT_15m/data/spot/daily/klines/ETHUSDT/15m/")
    spot_files = sorted(spot_path.glob("*.csv"))
    
    if spot_files:
        # Parse dates from filenames
        spot_dates = []
        for f in spot_files:
            date_str = f.stem.split('-15m-')[1]
            spot_dates.append(datetime.strptime(date_str, "%Y-%m-%d"))
        
        print(f"📊 SPOT DATA:")
        print(f"   Files: {len(spot_files)}")
        print(f"   Date range: {min(spot_dates).date()} to {max(spot_dates).date()}")
        print(f"   Years covered: {sorted(set(d.year for d in spot_dates))}")
    
    print("\n📈 FUTURES DATA:")
    
    # Check each futures contract
    contracts = [
        "ETHUSD_230331", "ETHUSD_230630", "ETHUSD_230929", "ETHUSD_231229",
        "ETHUSD_240329", "ETHUSD_240628", "ETHUSD_240927", "ETHUSD_241227"
    ]
    
    for contract in contracts:
        contract_path = Path(f"quarterly_15m_data/{contract}_15m/data/futures/cm/daily/klines/{contract}/15m/")
        if contract_path.exists():
            files = sorted(contract_path.glob("*.csv"))
            if files:
                # Parse dates
                dates = []
                for f in files:
                    date_str = f.stem.split('-15m-')[1]
                    dates.append(datetime.strptime(date_str, "%Y-%m-%d"))
                
                expiry_str = contract.split('_')[1]
                expiry = datetime.strptime(f"20{expiry_str}", "%Y%m%d")
                
                print(f"\n   {contract}:")
                print(f"      Files: {len(files)}")
                print(f"      Trading period: {min(dates).date()} to {max(dates).date()}")
                print(f"      Expiry: {expiry.date()}")
                print(f"      Active months: {(max(dates) - min(dates)).days / 30:.1f}")

if __name__ == "__main__":
    check_date_ranges()