#!/usr/bin/env python3
"""
Final Comprehensive Basis Analysis
==================================
Complete spot vs futures basis analysis with proper CSV handling.
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from pathlib import Path
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

def load_spot_data_properly(symbol='BTC', sample_size=30):
    """Load spot data with proper CSV handling."""
    
    print(f"📊 Loading {symbol} spot data...")
    
    if symbol == 'BTC':
        spot_symbol = 'BTCUSDT'
    elif symbol == 'ETH':
        spot_symbol = 'ETHUSDT'
    else:
        return None
        
    spot_dir = Path(f"spot_15m_data/{spot_symbol}_15m")
    data_path = spot_dir / "data" / "spot" / "daily" / "klines" / spot_symbol / "15m"
    
    if not data_path.exists():
        print(f"❌ Path not found: {data_path}")
        return None
    
    # Get recent files for analysis
    csv_files = sorted(list(data_path.glob("*.csv")))[-sample_size:]
    print(f"📁 Loading {len(csv_files)} recent files")
    
    if len(csv_files) == 0:
        return None
    
    # Define column names for spot data (no headers)
    spot_columns = ['open_time', 'open', 'high', 'low', 'close', 'volume', 
                   'close_time', 'quote_volume', 'count', 'taker_buy_volume', 
                   'taker_buy_quote_volume', 'ignore']
    
    dfs = []
    for file in csv_files:
        try:
            # Check if first line looks like data or header
            with open(file, 'r') as f:
                first_line = f.readline().strip()
            
            if first_line.startswith('open_time') or 'open_time' in first_line:
                # File has header
                df = pd.read_csv(file)
            else:
                # File has no header
                df = pd.read_csv(file, names=spot_columns, header=None)
            
            dfs.append(df)
        except Exception as e:
            print(f"   ⚠️  Error reading {file.name}: {e}")
            continue
    
    if len(dfs) == 0:
        return None
    
    combined_df = pd.concat(dfs, ignore_index=True)
    
    # Ensure we have the right columns
    if 'open_time' not in combined_df.columns:
        print("❌ Could not find 'open_time' column")
        return None
    
    combined_df['datetime'] = pd.to_datetime(combined_df['open_time'], unit='ms')
    combined_df = combined_df.sort_values('datetime')
    combined_df = combined_df.drop_duplicates(subset=['datetime'])
    
    # Convert to numeric and clean
    combined_df['close'] = pd.to_numeric(combined_df['close'], errors='coerce')
    combined_df = combined_df.dropna(subset=['close'])
    
    # Sample every 4th point (hourly from 15min)
    combined_df = combined_df.iloc[::4].copy()
    
    print(f"✅ Loaded {len(combined_df):,} {symbol} spot points")
    print(f"📅 Range: {combined_df['datetime'].min()} to {combined_df['datetime'].max()}")
    print(f"💰 Price: ${combined_df['close'].min():.2f} - ${combined_df['close'].max():.2f}")
    
    return combined_df

def load_futures_data_properly(contract, sample_size=30):
    """Load futures data with proper CSV handling."""
    
    print(f"📊 Loading {contract} futures data...")
    
    contract_dir = Path(f"quarterly_15m_data/{contract}_15m")
    data_path = contract_dir / "data" / "futures" / "cm" / "daily" / "klines" / contract / "15m"
    
    if not data_path.exists():
        print(f"❌ Path not found: {data_path}")
        return None
    
    csv_files = sorted(list(data_path.glob("*.csv")))[-sample_size:]
    print(f"📁 Loading {len(csv_files)} recent files")
    
    if len(csv_files) == 0:
        return None
    
    # Futures files typically have headers
    dfs = []
    for file in csv_files:
        try:
            df = pd.read_csv(file)
            dfs.append(df)
        except Exception as e:
            print(f"   ⚠️  Error reading {file.name}: {e}")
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
    
    # Parse expiry date
    date_part = contract.split('_')[1]
    year = 2000 + int(date_part[:2])
    month = int(date_part[2:4])
    day = int(date_part[4:6])
    expiry = datetime(year, month, day)
    combined_df['expiry'] = expiry
    combined_df['contract'] = contract
    
    print(f"✅ Loaded {len(combined_df):,} futures points")
    print(f"📅 Expiry: {expiry.strftime('%Y-%m-%d')}")
    
    return combined_df

def calculate_basis_and_apr(spot_data, futures_data):
    """Calculate basis and APR from spot and futures data."""
    
    print("🧮 Calculating basis and APR...")
    
    # Merge on datetime
    merged = pd.merge(spot_data[['datetime', 'close']], 
                     futures_data[['datetime', 'close', 'expiry', 'contract']],
                     on='datetime', suffixes=('_spot', '_futures'))
    
    if len(merged) == 0:
        print("❌ No overlapping data")
        return None
    
    # Calculate basis metrics
    merged['basis'] = merged['close_futures'] - merged['close_spot']
    merged['basis_pct'] = (merged['basis'] / merged['close_spot']) * 100
    
    # Time to expiry calculations
    merged['days_to_expiry'] = (merged['expiry'] - merged['datetime']).dt.days
    merged['years_to_expiry'] = merged['days_to_expiry'] / 365.25
    
    # APR calculation: (Futures/Spot - 1) / Time_to_Expiry * 100
    merged['price_ratio'] = merged['close_futures'] / merged['close_spot']
    
    # Filter out invalid time periods
    valid_mask = (
        (merged['days_to_expiry'] > 0) & 
        (merged['days_to_expiry'] < 400) & 
        (merged['years_to_expiry'] > 0.001)  # At least ~4 hours to expiry
    )
    
    merged = merged[valid_mask].copy()
    
    if len(merged) == 0:
        print("❌ No valid data after filtering")
        return None
    
    # Calculate APR
    merged['apr'] = ((merged['price_ratio'] - 1) / merged['years_to_expiry']) * 100
    
    # Filter extreme APRs
    merged = merged[merged['apr'].abs() < 500].copy()
    
    if len(merged) == 0:
        print("❌ No valid APR data")
        return None
    
    print(f"✅ Calculated {len(merged):,} basis points")
    print(f"📊 Basis range: ${merged['basis'].min():.2f} to ${merged['basis'].max():.2f}")
    print(f"📈 APR range: {merged['apr'].min():.2f}% to {merged['apr'].max():.2f}%")
    print(f"⭐ Average APR: {merged['apr'].mean():.2f}%")
    
    return merged

def create_professional_basis_chart(asset, basis_results):
    """Create professional basis analysis chart."""
    
    print(f"📊 Creating {asset} professional basis chart...")
    
    # Create comprehensive figure
    fig, axes = plt.subplots(3, 2, figsize=(18, 15))
    fig.suptitle(f'{asset} Quarterly Futures - Cash-Carry Analysis (Real Data)', 
                fontsize=16, fontweight='bold')
    
    colors = plt.cm.viridis(np.linspace(0, 1, len(basis_results)))
    
    # 1. Basis Evolution Over Time
    ax1 = axes[0, 0]
    for i, (contract, data) in enumerate(basis_results.items()):
        if data is not None and len(data) > 0:
            contract_name = contract.split('_')[1]
            ax1.plot(data['datetime'], data['basis'], 
                    color=colors[i], linewidth=1.5, 
                    label=f'{contract_name}', alpha=0.8)
    
    ax1.axhline(y=0, color='red', linestyle='--', alpha=0.5, linewidth=1)
    ax1.set_title('Basis Evolution (Futures - Spot)', fontweight='bold')
    ax1.set_ylabel('Basis (USD)', fontweight='bold')
    ax1.legend(fontsize=9)
    ax1.grid(True, alpha=0.3)
    ax1.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
    plt.setp(ax1.xaxis.get_majorticklabels(), rotation=45)
    
    # 2. APR Evolution Over Time
    ax2 = axes[0, 1]
    for i, (contract, data) in enumerate(basis_results.items()):
        if data is not None and len(data) > 0:
            contract_name = contract.split('_')[1]
            ax2.plot(data['datetime'], data['apr'], 
                    color=colors[i], linewidth=1.5, 
                    label=f'{contract_name}', alpha=0.8)
    
    # Add reference lines
    for ref_apr, color, label in [(0, 'red', '0%'), (5, 'green', '5%'), 
                                 (10, 'orange', '10%'), (20, 'purple', '20%')]:
        ax2.axhline(y=ref_apr, color=color, linestyle='--', alpha=0.5, linewidth=1)
        ax2.text(ax2.get_xlim()[1], ref_apr, f'  {label}', 
                va='center', fontsize=8, color=color)
    
    ax2.set_title('Annualized APR from Cash-Carry', fontweight='bold')
    ax2.set_ylabel('APR (%)', fontweight='bold')
    ax2.legend(fontsize=9)
    ax2.grid(True, alpha=0.3)
    ax2.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
    plt.setp(ax2.xaxis.get_majorticklabels(), rotation=45)
    
    # 3. APR Distribution (Box Plot)
    ax3 = axes[1, 0]
    apr_data = []
    contract_labels = []
    for contract, data in basis_results.items():
        if data is not None and len(data) > 0:
            apr_data.append(data['apr'].values)
            contract_labels.append(contract.split('_')[1])
    
    if apr_data:
        bp = ax3.boxplot(apr_data, labels=contract_labels, patch_artist=True)
        for patch, color in zip(bp['boxes'], colors):
            patch.set_facecolor(color)
            patch.set_alpha(0.7)
    
    ax3.set_title('APR Distribution by Contract', fontweight='bold')
    ax3.set_ylabel('APR (%)', fontweight='bold')
    ax3.grid(True, alpha=0.3)
    ax3.tick_params(axis='x', rotation=45)
    
    # 4. APR vs Days to Expiry Scatter
    ax4 = axes[1, 1]
    for i, (contract, data) in enumerate(basis_results.items()):
        if data is not None and len(data) > 0:
            ax4.scatter(data['days_to_expiry'], data['apr'], 
                       color=colors[i], alpha=0.6, s=15, 
                       label=contract.split('_')[1])
    
    ax4.set_title('APR vs Time to Expiry', fontweight='bold')
    ax4.set_xlabel('Days to Expiry', fontweight='bold')
    ax4.set_ylabel('APR (%)', fontweight='bold')
    ax4.legend(fontsize=9)
    ax4.grid(True, alpha=0.3)
    
    # 5. Profitability Analysis
    ax5 = axes[2, 0]
    
    profit_thresholds = [0, 3, 5, 10, 15, 20]
    contract_names = []
    profit_percentages = []
    
    for contract, data in basis_results.items():
        if data is not None and len(data) > 0:
            contract_names.append(contract.split('_')[1])
            # Calculate percentage above each threshold
            percentages = []
            for threshold in profit_thresholds:
                pct = (data['apr'] > threshold).mean() * 100
                percentages.append(pct)
            profit_percentages.append(percentages)
    
    if contract_names:
        x = np.arange(len(contract_names))
        width = 0.12
        
        for i, threshold in enumerate(profit_thresholds):
            values = [p[i] for p in profit_percentages]
            ax5.bar(x + i*width, values, width, 
                   label=f'>{threshold}%', alpha=0.8)
        
        ax5.set_title('Profitability Analysis', fontweight='bold')
        ax5.set_xlabel('Contract', fontweight='bold')
        ax5.set_ylabel('% of Time Above Threshold', fontweight='bold')
        ax5.set_xticks(x + width * 2.5)
        ax5.set_xticklabels(contract_names, rotation=45)
        ax5.legend(fontsize=8)
        ax5.grid(True, alpha=0.3)
    
    # 6. Summary Statistics Table
    ax6 = axes[2, 1]
    ax6.axis('off')
    
    # Calculate comprehensive statistics
    summary_stats = []
    all_data_points = []
    
    for contract, data in basis_results.items():
        if data is not None and len(data) > 0:
            all_data_points.append(data)
            
            stats = {
                'Contract': contract.split('_')[1],
                'Points': f"{len(data):,}",
                'Avg APR': f"{data['apr'].mean():.2f}%",
                'Median APR': f"{data['apr'].median():.2f}%",
                'Std APR': f"{data['apr'].std():.2f}%",
                'Max APR': f"{data['apr'].max():.1f}%",
                'Profitable (>3%)': f"{(data['apr'] > 3).mean()*100:.1f}%",
                'High Yield (>10%)': f"{(data['apr'] > 10).mean()*100:.1f}%"
            }
            summary_stats.append(list(stats.values()))
    
    # Overall portfolio statistics
    if all_data_points:
        combined_data = pd.concat(all_data_points)
        
        overall_text = f"""📊 OVERALL {asset} CASH-CARRY STATISTICS
        
Total Data Points: {len(combined_data):,}
Average APR: {combined_data['apr'].mean():.2f}%
Median APR: {combined_data['apr'].median():.2f}%
Standard Deviation: {combined_data['apr'].std():.2f}%
        
PROFITABILITY ANALYSIS:
• Positive APR: {(combined_data['apr'] > 0).mean()*100:.1f}% of time
• APR > 3%: {(combined_data['apr'] > 3).mean()*100:.1f}% of time
• APR > 5%: {(combined_data['apr'] > 5).mean()*100:.1f}% of time
• APR > 10%: {(combined_data['apr'] > 10).mean()*100:.1f}% of time
• APR > 20%: {(combined_data['apr'] > 20).mean()*100:.1f}% of time

RISK METRICS:
• Sharpe Ratio: {combined_data['apr'].mean() / combined_data['apr'].std():.2f}
• Max APR: {combined_data['apr'].max():.1f}%
• Min APR: {combined_data['apr'].min():.1f}%
• 95th Percentile: {combined_data['apr'].quantile(0.95):.1f}%
• 5th Percentile: {combined_data['apr'].quantile(0.05):.1f}%"""
        
        ax6.text(0.05, 0.95, overall_text, transform=ax6.transAxes, 
                fontsize=10, verticalalignment='top', fontweight='bold',
                bbox=dict(boxstyle='round,pad=0.5', facecolor='lightblue', alpha=0.8))
    
    plt.tight_layout()
    
    # Save chart
    output_dir = Path("basis_analysis_charts")
    output_dir.mkdir(exist_ok=True)
    
    filename = f"{asset.lower()}_comprehensive_basis_analysis.png"
    filepath = output_dir / filename
    plt.savefig(filepath, dpi=300, bbox_inches='tight', facecolor='white')
    plt.close()
    
    print(f"💾 Saved: {filename}")
    return filepath

def main():
    """Main execution."""
    
    print("🎯 COMPREHENSIVE CASH-CARRY BASIS ANALYSIS")
    print("📊 Professional analysis with real Binance data")
    print("🚫 No mocked data - everything from actual spot & futures")
    print("=" * 70)
    
    assets_to_analyze = ['BTC', 'ETH']
    
    for asset in assets_to_analyze:
        print(f"\n{'='*20} ANALYZING {asset} {'='*20}")
        
        # Load spot data
        spot_data = load_spot_data_properly(asset, sample_size=50)
        if spot_data is None:
            print(f"❌ Could not load {asset} spot data")
            continue
        
        # Define contracts to analyze
        if asset == 'BTC':
            contracts = ['BTCUSD_240628', 'BTCUSD_240927', 'BTCUSD_241227']
        elif asset == 'ETH':
            contracts = ['ETHUSD_240628', 'ETHUSD_240927', 'ETHUSD_241227']
        
        basis_results = {}
        
        # Analyze each contract
        for contract in contracts:
            print(f"\n--- Processing {contract} ---")
            
            futures_data = load_futures_data_properly(contract, sample_size=50)
            if futures_data is None:
                print(f"❌ Could not load {contract} data")
                continue
            
            basis_data = calculate_basis_and_apr(spot_data, futures_data)
            if basis_data is None:
                print(f"❌ Could not calculate basis for {contract}")
                continue
            
            basis_results[contract] = basis_data
            print(f"✅ {contract} analysis complete")
        
        if len(basis_results) == 0:
            print(f"❌ No basis data for {asset}")
            continue
        
        # Create comprehensive chart
        chart_path = create_professional_basis_chart(asset, basis_results)
        
        print(f"\n🎉 {asset} ANALYSIS COMPLETE")
        print(f"📊 Analyzed {len(basis_results)} contracts")
        print(f"📈 Chart: {chart_path.name}")
        
        # Print summary
        all_basis_data = pd.concat([data for data in basis_results.values()])
        print(f"\n📈 {asset} SUMMARY:")
        print(f"   • Total data points: {len(all_basis_data):,}")
        print(f"   • Average APR: {all_basis_data['apr'].mean():.2f}%")
        print(f"   • Profitable opportunities (>3%): {(all_basis_data['apr'] > 3).mean()*100:.1f}%")
        print(f"   • High-yield opportunities (>10%): {(all_basis_data['apr'] > 10).mean()*100:.1f}%")
        print(f"   • Maximum APR observed: {all_basis_data['apr'].max():.1f}%")
    
    print(f"\n🎯 COMPREHENSIVE ANALYSIS COMPLETE")
    print(f"✅ Real cash-carry opportunity analysis")
    print(f"📈 Ready for systematic trading strategies")

if __name__ == "__main__":
    main()