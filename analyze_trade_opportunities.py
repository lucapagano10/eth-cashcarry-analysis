#!/usr/bin/env python3
"""
Analyze trade opportunities to understand why we're not getting many trades
"""

import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

# Load the same data
def load_data():
    spot_path = Path("spot_15m_data/ETHUSDT_15m/data/spot/daily/klines/ETHUSDT/15m/")
    spot_files = sorted(spot_path.glob("*.csv"))
    
    spot_data = []
    for file in spot_files:
        if '2022' in file.name or '2023' in file.name or '2024' in file.name:
            try:
                df = pd.read_csv(file, header=None)
                df.columns = ['timestamp', 'open', 'high', 'low', 'close', 'volume', 
                             'close_time', 'quote_volume', 'trades', 'taker_buy_base', 
                             'taker_buy_quote', 'ignore']
                df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
                df['spot_price'] = df['close'].astype(float)
                spot_data.append(df[['timestamp', 'spot_price']])
            except:
                continue
    
    spot_df = pd.concat(spot_data).sort_values('timestamp')
    
    contracts = [
        "ETHUSD_230331", "ETHUSD_230630", "ETHUSD_230929", "ETHUSD_231229",
        "ETHUSD_240329", "ETHUSD_240628", "ETHUSD_240927", "ETHUSD_241227"
    ]
    
    all_data = []
    
    for contract in contracts:
        contract_path = Path(f"quarterly_15m_data/{contract}_15m/data/futures/cm/daily/klines/{contract}/15m/")
        
        if not contract_path.exists():
            continue
        
        expiry_str = contract.split('_')[1]
        expiry = datetime.strptime(f"20{expiry_str}", "%Y%m%d")
        
        files = sorted(contract_path.glob("*.csv"))
        
        futures_data = []
        for file in files:
            try:
                df = pd.read_csv(file)
                df = df.rename(columns={'open_time': 'timestamp'})
                df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
                df['futures_price'] = df['close'].astype(float)
                futures_data.append(df[['timestamp', 'futures_price']])
            except:
                continue
        
        if not futures_data:
            continue
            
        futures_df = pd.concat(futures_data).sort_values('timestamp')
        
        spot_hourly = spot_df.set_index('timestamp').resample('1h').last().dropna()
        futures_hourly = futures_df.set_index('timestamp').resample('1h').last().dropna()
        
        merged = pd.merge(
            futures_hourly,
            spot_hourly,
            left_index=True,
            right_index=True,
            how='inner'
        )
        
        if len(merged) > 0:
            merged = merged.reset_index()
            merged['contract'] = contract
            merged['expiry'] = expiry
            merged['days_to_expiry'] = (merged['expiry'] - merged['timestamp']).dt.total_seconds() / 86400
            merged['apr'] = ((merged['futures_price'] / merged['spot_price'] - 1) / merged['days_to_expiry']) * 365 * 100
            
            merged = merged[merged['days_to_expiry'] > 1]
            merged = merged[merged['apr'].between(-50, 200)]
            
            all_data.append(merged)
    
    return pd.concat(all_data).sort_values('timestamp').reset_index(drop=True)

# Analyze opportunities
df = load_data()
print(f"Total data points: {len(df):,}")
print(f"\nAPR Distribution:")
print(f"  Min: {df['apr'].min():.2f}%")
print(f"  25th: {df['apr'].quantile(0.25):.2f}%")
print(f"  50th: {df['apr'].quantile(0.50):.2f}%")
print(f"  75th: {df['apr'].quantile(0.75):.2f}%")
print(f"  Max: {df['apr'].max():.2f}%")

print(f"\nOpportunities by threshold:")
for threshold in [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 15]:
    count = len(df[df['apr'] > threshold])
    pct = count / len(df) * 100
    print(f"  APR > {threshold:2}%: {count:6,} ({pct:5.1f}%)")

print(f"\nContracts with data:")
for contract in df['contract'].unique():
    contract_df = df[df['contract'] == contract]
    print(f"  {contract}: {len(contract_df):,} points, APR range {contract_df['apr'].min():.1f}% to {contract_df['apr'].max():.1f}%")

# Simulate a simple strategy
print(f"\nSimulating strategy with APR > 5%, TP = 2%:")
positions = {}
trades = []

for idx, row in df.iterrows():
    contract = row['contract']
    apr = row['apr']
    timestamp = row['timestamp']
    days_to_expiry = row['days_to_expiry']
    
    # Check exits
    if contract in positions:
        entry_apr = positions[contract]['entry_apr']
        if apr <= 2 or days_to_expiry < 3:
            trades.append({
                'contract': contract,
                'entry_apr': entry_apr,
                'exit_apr': apr
            })
            del positions[contract]
    
    # Check entries
    if contract not in positions and apr > 5 and days_to_expiry > 10:
        positions[contract] = {'entry_apr': apr, 'entry_time': timestamp}

print(f"Total trades executed: {len(trades)}")
print(f"Open positions at end: {len(positions)}")

# Check if we're handling multiple contracts simultaneously
print(f"\nMax simultaneous contracts in data:")
df['date'] = df['timestamp'].dt.date
contracts_per_date = df.groupby('date')['contract'].nunique()
print(f"  Average: {contracts_per_date.mean():.1f}")
print(f"  Maximum: {contracts_per_date.max()}")
print(f"  Days with multiple contracts: {len(contracts_per_date[contracts_per_date > 1])}")