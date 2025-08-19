#!/usr/bin/env python3
"""
Smart Basis Analysis - Overlapping Data
=======================================
Smart basis analysis that ensures overlapping time periods.
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from pathlib import Path
from datetime import datetime, timedelta
import warnings
import glob
warnings.filterwarnings('ignore')

def find_overlapping_data_files(spot_dir, futures_dir, target_overlap=30):
    """Find files with overlapping dates between spot and futures."""
    
    print("🔍 Finding overlapping data files...")
    
    # Get all spot files
    spot_files = list(spot_dir.glob("*.csv"))
    futures_files = list(futures_dir.glob("*.csv"))
    
    if len(spot_files) == 0 or len(futures_files) == 0:
        return [], []
    
    # Extract dates from filenames
    def extract_date(filename):
        try:
            # Look for date pattern YYYY-MM-DD in filename
            parts = filename.stem.split('-')
            for i, part in enumerate(parts):
                if len(part) == 4 and part.isdigit() and int(part) > 2020:
                    # Found year, next two should be month and day
                    if i + 2 < len(parts):
                        year = int(part)
                        month = int(parts[i+1])
                        day = int(parts[i+2])
                        return datetime(year, month, day)
            return None
        except:
            return None
    
    # Get dates for all files
    spot_dates = []
    futures_dates = []
    
    for file in spot_files:
        date = extract_date(file)
        if date:
            spot_dates.append((date, file))
    
    for file in futures_files:
        date = extract_date(file)
        if date:
            futures_dates.append((date, file))
    
    # Sort by date
    spot_dates.sort()
    futures_dates.sort()
    
    # Find overlapping dates
    spot_date_set = set([d[0] for d in spot_dates])
    futures_date_set = set([d[0] for d in futures_dates])
    overlapping_dates = spot_date_set & futures_date_set
    
    print(f"   📅 Spot files: {len(spot_dates)} dates")
    print(f"   📅 Futures files: {len(futures_dates)} dates")
    print(f"   📅 Overlapping dates: {len(overlapping_dates)}")
    
    if len(overlapping_dates) == 0:
        # Try to find close dates (within a few days)
        print("   🔍 Looking for close dates...")
        close_matches = []
        
        for spot_date, spot_file in spot_dates:
            for futures_date, futures_file in futures_dates:
                days_diff = abs((spot_date - futures_date).days)
                if days_diff <= 3:  # Within 3 days
                    close_matches.append((spot_date, spot_file, futures_file, days_diff))
        
        if close_matches:
            # Sort by smallest difference and take best matches
            close_matches.sort(key=lambda x: x[3])
            selected_matches = close_matches[:target_overlap]
            
            spot_files_selected = [match[1] for match in selected_matches]
            futures_files_selected = [match[2] for match in selected_matches]
            
            print(f"   ✅ Found {len(selected_matches)} close date matches")
            return spot_files_selected, futures_files_selected
        
        return [], []
    
    # Select files with overlapping dates (take most recent)
    overlapping_sorted = sorted(list(overlapping_dates))[-target_overlap:]
    
    spot_files_selected = []
    futures_files_selected = []
    
    for target_date in overlapping_sorted:
        # Find files for this date
        spot_file = next((f for d, f in spot_dates if d == target_date), None)
        futures_file = next((f for d, f in futures_dates if d == target_date), None)
        
        if spot_file and futures_file:
            spot_files_selected.append(spot_file)
            futures_files_selected.append(futures_file)
    
    print(f"   ✅ Selected {len(spot_files_selected)} overlapping file pairs")
    return spot_files_selected, futures_files_selected

def load_data_safe(files, has_header=True):
    """Safely load CSV data with timestamp handling."""
    
    column_names = ['open_time', 'open', 'high', 'low', 'close', 'volume', 
                   'close_time', 'quote_volume', 'count', 'taker_buy_volume', 
                   'taker_buy_quote_volume', 'ignore']
    
    dfs = []
    for file in files:
        try:
            if has_header:
                df = pd.read_csv(file)
            else:
                df = pd.read_csv(file, names=column_names, header=None)
            
            # Convert timestamp safely
            df['open_time'] = pd.to_numeric(df['open_time'], errors='coerce')
            
            # Filter out invalid timestamps (too far in future or past)
            current_time_ms = datetime.now().timestamp() * 1000
            past_time_ms = datetime(2020, 1, 1).timestamp() * 1000
            
            valid_timestamps = (
                (df['open_time'] >= past_time_ms) & 
                (df['open_time'] <= current_time_ms)
            )
            
            df = df[valid_timestamps].copy()
            
            if len(df) > 0:
                df['datetime'] = pd.to_datetime(df['open_time'], unit='ms', errors='coerce')
                df = df.dropna(subset=['datetime'])
                dfs.append(df)
                
        except Exception as e:
            print(f"   ⚠️  Error with {file.name}: {e}")
            continue
    
    if len(dfs) == 0:
        return None
    
    combined_df = pd.concat(dfs, ignore_index=True)
    combined_df = combined_df.sort_values('datetime')
    combined_df = combined_df.drop_duplicates(subset=['datetime'])
    
    # Convert prices to numeric
    combined_df['close'] = pd.to_numeric(combined_df['close'], errors='coerce')
    combined_df = combined_df.dropna(subset=['close'])
    
    # Sample every 4th point for efficiency (hourly from 15min)
    if len(combined_df) > 1000:
        combined_df = combined_df.iloc[::4].copy()
    
    return combined_df

def analyze_asset_basis(asset='BTC'):
    """Analyze basis for an asset with smart data selection."""
    
    print(f"\n📊 ANALYZING {asset} BASIS")
    print("=" * 50)
    
    # Define paths and contracts
    if asset == 'BTC':
        spot_symbol = 'BTCUSDT'
        contracts = ['BTCUSD_240628', 'BTCUSD_240927', 'BTCUSD_241227']
    elif asset == 'ETH':
        spot_symbol = 'ETHUSDT'
        contracts = ['ETHUSD_240628', 'ETHUSD_240927', 'ETHUSD_241227']
    else:
        return None
    
    spot_base_dir = Path(f"spot_15m_data/{spot_symbol}_15m/data/spot/daily/klines/{spot_symbol}/15m")
    
    if not spot_base_dir.exists():
        print(f"❌ Spot directory not found: {spot_base_dir}")
        return None
    
    results = {}
    
    # Analyze each contract
    for contract in contracts:
        print(f"\n--- Analyzing {contract} ---")
        
        futures_dir = Path(f"quarterly_15m_data/{contract}_15m/data/futures/cm/daily/klines/{contract}/15m")
        
        if not futures_dir.exists():
            print(f"❌ Futures directory not found: {futures_dir}")
            continue
        
        # Find overlapping files
        spot_files, futures_files = find_overlapping_data_files(spot_base_dir, futures_dir)
        
        if len(spot_files) == 0 or len(futures_files) == 0:
            print(f"❌ No overlapping data found")
            continue
        
        # Load data
        print("📊 Loading spot data...")
        spot_data = load_data_safe(spot_files, has_header=False)
        
        print("📊 Loading futures data...")
        futures_data = load_data_safe(futures_files, has_header=True)
        
        if spot_data is None or futures_data is None:
            print("❌ Could not load data")
            continue
        
        print(f"✅ Spot: {len(spot_data):,} points from {spot_data['datetime'].min()} to {spot_data['datetime'].max()}")
        print(f"✅ Futures: {len(futures_data):,} points from {futures_data['datetime'].min()} to {futures_data['datetime'].max()}")
        
        # Calculate basis
        basis_data = calculate_basis_smart(spot_data, futures_data, contract)
        
        if basis_data is not None:
            results[contract] = basis_data
            print(f"✅ {contract} basis analysis complete")
        else:
            print(f"❌ {contract} basis calculation failed")
    
    return results

def calculate_basis_smart(spot_data, futures_data, contract):
    """Smart basis calculation with overlap detection."""
    
    print("🧮 Calculating basis metrics...")
    
    # Parse expiry
    date_part = contract.split('_')[1]
    year = 2000 + int(date_part[:2])
    month = int(date_part[2:4])
    day = int(date_part[4:6])
    expiry = datetime(year, month, day)
    
    # Merge on datetime with tolerance for slight differences
    merged = pd.merge_asof(
        spot_data[['datetime', 'close']].sort_values('datetime'), 
        futures_data[['datetime', 'close']].sort_values('datetime'),
        on='datetime',
        suffixes=('_spot', '_futures'),
        tolerance=pd.Timedelta('1H')  # Allow 1 hour difference
    )
    
    if len(merged) == 0:
        print("❌ No data after merge")
        return None
    
    # Remove rows with NaN values
    merged = merged.dropna()
    
    if len(merged) == 0:
        print("❌ No valid data after cleaning")
        return None
    
    # Calculate basis and APR
    merged['basis'] = merged['close_futures'] - merged['close_spot']
    merged['basis_pct'] = (merged['basis'] / merged['close_spot']) * 100
    
    # Time calculations
    merged['expiry'] = expiry
    merged['days_to_expiry'] = (expiry - merged['datetime']).dt.days
    merged['years_to_expiry'] = merged['days_to_expiry'] / 365.25
    
    # Filter valid periods
    merged = merged[
        (merged['days_to_expiry'] > 0) & 
        (merged['days_to_expiry'] < 365) & 
        (merged['years_to_expiry'] > 0.001)
    ].copy()
    
    if len(merged) == 0:
        print("❌ No valid time periods")
        return None
    
    # Calculate APR
    merged['apr'] = ((merged['close_futures'] / merged['close_spot'] - 1) / merged['years_to_expiry']) * 100
    
    # Filter extreme values
    merged = merged[merged['apr'].abs() < 500].copy()
    
    if len(merged) == 0:
        print("❌ No valid APR data")
        return None
    
    merged['contract'] = contract
    
    print(f"✅ Basis calculation complete: {len(merged):,} points")
    print(f"   📊 Average APR: {merged['apr'].mean():.2f}%")
    print(f"   📈 APR range: {merged['apr'].min():.1f}% to {merged['apr'].max():.1f}%")
    print(f"   💰 Profitable (>3%): {(merged['apr'] > 3).mean()*100:.1f}% of time")
    
    return merged

def create_basis_visualization(asset, basis_results):
    """Create basis visualization."""
    
    print(f"📊 Creating {asset} basis visualization...")
    
    if len(basis_results) == 0:
        print("❌ No data to visualize")
        return None
    
    fig, axes = plt.subplots(2, 2, figsize=(16, 12))
    fig.suptitle(f'{asset} Cash-Carry Analysis - Real Data', fontsize=16, fontweight='bold')
    
    colors = plt.cm.viridis(np.linspace(0, 1, len(basis_results)))
    
    # 1. APR Evolution
    ax1 = axes[0, 0]
    for i, (contract, data) in enumerate(basis_results.items()):
        contract_name = contract.split('_')[1]
        ax1.plot(data['datetime'], data['apr'], 
                color=colors[i], linewidth=1.5, 
                label=f'{contract_name}', alpha=0.8)
    
    ax1.axhline(y=0, color='red', linestyle='--', alpha=0.5)
    ax1.axhline(y=5, color='green', linestyle='--', alpha=0.5, label='5% APR')
    ax1.axhline(y=10, color='orange', linestyle='--', alpha=0.5, label='10% APR')
    
    ax1.set_title('Annualized APR from Basis', fontweight='bold')
    ax1.set_ylabel('APR (%)', fontweight='bold')
    ax1.legend()
    ax1.grid(True, alpha=0.3)
    
    # 2. Basis Evolution
    ax2 = axes[0, 1]
    for i, (contract, data) in enumerate(basis_results.items()):
        contract_name = contract.split('_')[1]
        ax2.plot(data['datetime'], data['basis'], 
                color=colors[i], linewidth=1.5, 
                label=f'{contract_name}', alpha=0.8)
    
    ax2.axhline(y=0, color='red', linestyle='--', alpha=0.5)
    ax2.set_title('Basis Evolution (Futures - Spot)', fontweight='bold')
    ax2.set_ylabel('Basis (USD)', fontweight='bold')
    ax2.legend()
    ax2.grid(True, alpha=0.3)
    
    # 3. APR Distribution
    ax3 = axes[1, 0]
    apr_data = [data['apr'].values for data in basis_results.values()]
    contract_labels = [contract.split('_')[1] for contract in basis_results.keys()]
    
    bp = ax3.boxplot(apr_data, labels=contract_labels, patch_artist=True)
    for patch, color in zip(bp['boxes'], colors):
        patch.set_facecolor(color)
        patch.set_alpha(0.7)
    
    ax3.set_title('APR Distribution', fontweight='bold')
    ax3.set_ylabel('APR (%)', fontweight='bold')
    ax3.grid(True, alpha=0.3)
    
    # 4. Summary Statistics
    ax4 = axes[1, 1]
    ax4.axis('off')
    
    # Calculate overall statistics
    all_data = pd.concat(list(basis_results.values()))
    
    summary = f"""📊 {asset} CASH-CARRY SUMMARY

📈 OVERALL STATISTICS:
• Total Data Points: {len(all_data):,}
• Average APR: {all_data['apr'].mean():.2f}%
• Median APR: {all_data['apr'].median():.2f}%
• Standard Deviation: {all_data['apr'].std():.2f}%

💰 PROFITABILITY:
• Positive APR: {(all_data['apr'] > 0).mean()*100:.1f}%
• APR > 3%: {(all_data['apr'] > 3).mean()*100:.1f}%
• APR > 5%: {(all_data['apr'] > 5).mean()*100:.1f}%
• APR > 10%: {(all_data['apr'] > 10).mean()*100:.1f}%

📊 RISK METRICS:
• Max APR: {all_data['apr'].max():.1f}%
• Min APR: {all_data['apr'].min():.1f}%
• 95th Percentile: {all_data['apr'].quantile(0.95):.1f}%
• 5th Percentile: {all_data['apr'].quantile(0.05):.1f}%"""

    ax4.text(0.05, 0.95, summary, transform=ax4.transAxes, 
            fontsize=10, verticalalignment='top', fontweight='bold',
            bbox=dict(boxstyle='round,pad=0.5', facecolor='lightblue', alpha=0.8))
    
    plt.tight_layout()
    
    # Save
    output_dir = Path("basis_analysis_charts")
    output_dir.mkdir(exist_ok=True)
    
    filename = f"{asset.lower()}_smart_basis_analysis.png"
    filepath = output_dir / filename
    plt.savefig(filepath, dpi=300, bbox_inches='tight', facecolor='white')
    plt.close()
    
    print(f"💾 Saved: {filename}")
    return filepath

def main():
    """Main execution."""
    
    print("🎯 SMART CASH-CARRY BASIS ANALYSIS")
    print("📊 Intelligent overlap detection for real data analysis")
    print("=" * 70)
    
    results = {}
    
    for asset in ['BTC', 'ETH']:
        basis_data = analyze_asset_basis(asset)
        
        if basis_data and len(basis_data) > 0:
            chart_path = create_basis_visualization(asset, basis_data)
            results[asset] = {
                'data': basis_data,
                'chart': chart_path
            }
        else:
            print(f"❌ No results for {asset}")
    
    if results:
        print(f"\n🎉 SUCCESS: Smart basis analysis complete")
        for asset, result in results.items():
            all_data = pd.concat(list(result['data'].values()))
            print(f"📊 {asset}: {len(all_data):,} data points, {all_data['apr'].mean():.2f}% avg APR")
        
        print(f"\n🎯 ANALYSIS COMPLETE - Real cash-carry opportunities identified")
    else:
        print(f"\n❌ No basis analysis completed")

if __name__ == "__main__":
    main()