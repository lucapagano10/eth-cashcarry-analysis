#!/usr/bin/env python3
"""
Quick Basis Analysis - BTC Focus
================================
Fast basis analysis focusing on key BTC contracts.
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from pathlib import Path
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

def load_spot_btc_sample():
    """Load a sample of BTC spot data."""
    
    print("📊 Loading BTC spot sample...")
    
    spot_dir = Path("spot_15m_data/BTCUSDT_15m")
    data_path = spot_dir / "data" / "spot" / "daily" / "klines" / "BTCUSDT" / "15m"
    
    if not data_path.exists():
        print(f"❌ Path not found: {data_path}")
        return None
        
    # Get recent files only (last 50 for speed)
    csv_files = sorted(list(data_path.glob("*.csv")))[-50:]
    print(f"📁 Loading {len(csv_files)} recent spot files")
    
    if len(csv_files) == 0:
        return None
    
    # Load recent data with proper column names
    dfs = []
    column_names = ['open_time', 'open', 'high', 'low', 'close', 'volume', 
                   'close_time', 'quote_volume', 'count', 'taker_buy_volume', 
                   'taker_buy_quote_volume', 'ignore']
    
    for file in csv_files:
        try:
            df = pd.read_csv(file, names=column_names, header=None)
            dfs.append(df)
        except:
            continue
            
    if len(dfs) == 0:
        return None
        
    combined_df = pd.concat(dfs, ignore_index=True)
    combined_df['datetime'] = pd.to_datetime(combined_df['open_time'], unit='ms')
    combined_df = combined_df.sort_values('datetime')
    combined_df = combined_df.drop_duplicates(subset=['datetime'])
    
    # Convert to numeric
    combined_df['close'] = pd.to_numeric(combined_df['close'], errors='coerce')
    combined_df = combined_df.dropna(subset=['close'])
    
    # Sample every 4th point (hourly from 15min)
    combined_df = combined_df.iloc[::4].copy()
    
    print(f"✅ Loaded {len(combined_df):,} BTC spot points")
    print(f"📅 Range: {combined_df['datetime'].min()} to {combined_df['datetime'].max()}")
    
    return combined_df

def load_futures_contract_sample(contract):
    """Load a sample of futures contract data."""
    
    print(f"📊 Loading {contract} sample...")
    
    contract_dir = Path(f"quarterly_15m_data/{contract}_15m")
    data_path = contract_dir / "data" / "futures" / "cm" / "daily" / "klines" / contract / "15m"
    
    if not data_path.exists():
        print(f"❌ Path not found: {data_path}")
        return None
        
    # Get recent files for speed
    csv_files = sorted(list(data_path.glob("*.csv")))[-50:]
    print(f"📁 Loading {len(csv_files)} recent files")
    
    if len(csv_files) == 0:
        return None
    
    # Load futures data with proper column names
    dfs = []
    column_names = ['open_time', 'open', 'high', 'low', 'close', 'volume', 
                   'close_time', 'quote_volume', 'count', 'taker_buy_volume', 
                   'taker_buy_quote_volume', 'ignore']
    
    for file in csv_files:
        try:
            df = pd.read_csv(file, names=column_names, header=None)
            dfs.append(df)
        except:
            continue
            
    if len(dfs) == 0:
        return None
        
    combined_df = pd.concat(dfs, ignore_index=True)
    combined_df['datetime'] = pd.to_datetime(combined_df['open_time'], unit='ms')
    combined_df = combined_df.sort_values('datetime')
    combined_df = combined_df.drop_duplicates(subset=['datetime'])
    
    combined_df['close'] = pd.to_numeric(combined_df['close'], errors='coerce')
    combined_df = combined_df.dropna(subset=['close'])
    
    # Sample every 4th point
    combined_df = combined_df.iloc[::4].copy()
    
    # Parse expiry
    date_part = contract.split('_')[1]
    year = 2000 + int(date_part[:2])
    month = int(date_part[2:4])
    day = int(date_part[4:6])
    expiry = datetime(year, month, day)
    combined_df['expiry'] = expiry
    
    print(f"✅ Loaded {len(combined_df):,} futures points")
    
    return combined_df

def calculate_quick_basis(spot_data, futures_data, contract):
    """Quick basis calculation."""
    
    print(f"🧮 Calculating {contract} basis...")
    
    # Merge data
    merged = pd.merge(spot_data[['datetime', 'close']], 
                     futures_data[['datetime', 'close', 'expiry']],
                     on='datetime', suffixes=('_spot', '_futures'))
    
    if len(merged) == 0:
        return None
    
    # Calculate metrics
    merged['basis'] = merged['close_futures'] - merged['close_spot']
    merged['basis_pct'] = (merged['basis'] / merged['close_spot']) * 100
    
    # Time to expiry
    merged['days_to_expiry'] = (merged['expiry'] - merged['datetime']).dt.days
    merged['years_to_expiry'] = merged['days_to_expiry'] / 365.25
    
    # APR calculation
    merged['apr'] = ((merged['close_futures'] / merged['close_spot'] - 1) / merged['years_to_expiry']) * 100
    
    # Filter valid data
    merged = merged[
        (merged['days_to_expiry'] > 0) & 
        (merged['days_to_expiry'] < 400) & 
        (merged['apr'].abs() < 200)
    ].copy()
    
    if len(merged) == 0:
        return None
    
    print(f"✅ {contract}: {len(merged):,} basis points")
    print(f"   Average APR: {merged['apr'].mean():.2f}%")
    print(f"   APR Range: {merged['apr'].min():.1f}% to {merged['apr'].max():.1f}%")
    
    return merged

def create_quick_basis_chart(basis_results):
    """Create a quick basis analysis chart."""
    
    print("📊 Creating quick basis chart...")
    
    fig, axes = plt.subplots(2, 2, figsize=(16, 12))
    fig.suptitle('BTC Quarterly Futures - Quick Basis Analysis (Real Data)', fontsize=16, fontweight='bold')
    
    colors = plt.cm.viridis(np.linspace(0, 1, len(basis_results)))
    
    # 1. Basis Evolution
    ax1 = axes[0, 0]
    for i, (contract, data) in enumerate(basis_results.items()):
        if data is not None:
            ax1.plot(data['datetime'], data['basis'], 
                    color=colors[i], linewidth=1.5, 
                    label=contract.split('_')[1])
    
    ax1.axhline(y=0, color='red', linestyle='--', alpha=0.5)
    ax1.set_title('Basis Evolution (Futures - Spot)', fontweight='bold')
    ax1.set_ylabel('Basis (USD)', fontweight='bold')
    ax1.legend()
    ax1.grid(True, alpha=0.3)
    ax1.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
    plt.setp(ax1.xaxis.get_majorticklabels(), rotation=45)
    
    # 2. APR Evolution
    ax2 = axes[0, 1]
    for i, (contract, data) in enumerate(basis_results.items()):
        if data is not None:
            ax2.plot(data['datetime'], data['apr'], 
                    color=colors[i], linewidth=1.5,
                    label=contract.split('_')[1])
    
    ax2.axhline(y=0, color='red', linestyle='--', alpha=0.5)
    ax2.axhline(y=5, color='green', linestyle='--', alpha=0.5, label='5% APR')
    ax2.axhline(y=10, color='orange', linestyle='--', alpha=0.5, label='10% APR')
    ax2.set_title('Annualized APR from Basis', fontweight='bold')
    ax2.set_ylabel('APR (%)', fontweight='bold')
    ax2.legend()
    ax2.grid(True, alpha=0.3)
    ax2.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
    plt.setp(ax2.xaxis.get_majorticklabels(), rotation=45)
    
    # 3. APR Distribution
    ax3 = axes[1, 0]
    apr_data = []
    labels = []
    for contract, data in basis_results.items():
        if data is not None:
            apr_data.append(data['apr'].values)
            labels.append(contract.split('_')[1])
    
    if apr_data:
        bp = ax3.boxplot(apr_data, labels=labels, patch_artist=True)
        for patch, color in zip(bp['boxes'], colors):
            patch.set_facecolor(color)
            patch.set_alpha(0.7)
    
    ax3.set_title('APR Distribution by Contract', fontweight='bold')
    ax3.set_ylabel('APR (%)', fontweight='bold')
    ax3.grid(True, alpha=0.3)
    
    # 4. Summary Statistics
    ax4 = axes[1, 1]
    ax4.axis('off')
    
    # Calculate summary stats
    summary_text = "📊 SUMMARY STATISTICS\n\n"
    
    for contract, data in basis_results.items():
        if data is not None:
            summary_text += f"{contract.split('_')[1]}:\n"
            summary_text += f"  • Avg APR: {data['apr'].mean():.2f}%\n"
            summary_text += f"  • Median APR: {data['apr'].median():.2f}%\n"
            summary_text += f"  • Profitable (>3%): {(data['apr'] > 3).mean()*100:.1f}%\n"
            summary_text += f"  • High yield (>10%): {(data['apr'] > 10).mean()*100:.1f}%\n\n"
    
    # Overall stats
    all_data = pd.concat([data for data in basis_results.values() if data is not None])
    if len(all_data) > 0:
        summary_text += "📈 OVERALL:\n"
        summary_text += f"  • Total data points: {len(all_data):,}\n"
        summary_text += f"  • Average APR: {all_data['apr'].mean():.2f}%\n"
        summary_text += f"  • Profitable opportunities: {(all_data['apr'] > 3).mean()*100:.1f}%\n"
        summary_text += f"  • High-yield opportunities: {(all_data['apr'] > 10).mean()*100:.1f}%\n"
    
    ax4.text(0.05, 0.95, summary_text, transform=ax4.transAxes, 
            fontsize=10, verticalalignment='top', fontweight='bold',
            bbox=dict(boxstyle='round,pad=0.5', facecolor='lightblue', alpha=0.8))
    
    plt.tight_layout()
    
    # Save chart
    output_dir = Path("basis_analysis_charts")
    output_dir.mkdir(exist_ok=True)
    
    filename = "btc_quick_basis_analysis.png"
    filepath = output_dir / filename
    plt.savefig(filepath, dpi=300, bbox_inches='tight', facecolor='white')
    plt.close()
    
    print(f"💾 Saved: {filename}")
    return filepath

def main():
    """Main execution."""
    
    print("⚡ QUICK BTC BASIS ANALYSIS")
    print("📊 Fast analysis of key BTC quarterly contracts")
    print("=" * 60)
    
    # Load BTC spot data
    spot_data = load_spot_btc_sample()
    if spot_data is None:
        print("❌ Could not load BTC spot data")
        return
    
    # Key BTC contracts to analyze
    contracts = ['BTCUSD_240628', 'BTCUSD_240927', 'BTCUSD_241227']
    
    basis_results = {}
    
    for contract in contracts:
        futures_data = load_futures_contract_sample(contract)
        if futures_data is None:
            continue
            
        basis_data = calculate_quick_basis(spot_data, futures_data, contract)
        if basis_data is not None:
            basis_results[contract] = basis_data
    
    if len(basis_results) == 0:
        print("❌ No basis data calculated")
        return
    
    # Create chart
    chart_path = create_quick_basis_chart(basis_results)
    
    print(f"\n🎉 SUCCESS: Quick basis analysis complete")
    print(f"📊 Analyzed {len(basis_results)} contracts")
    print(f"📈 Chart saved: {chart_path}")
    
    # Print key insights
    print(f"\n🎯 KEY INSIGHTS:")
    for contract, data in basis_results.items():
        avg_apr = data['apr'].mean()
        profitable_pct = (data['apr'] > 3).mean() * 100
        print(f"  • {contract.split('_')[1]}: {avg_apr:.2f}% avg APR, {profitable_pct:.1f}% profitable")

if __name__ == "__main__":
    main()