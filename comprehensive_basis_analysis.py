#!/usr/bin/env python3
"""
Comprehensive Spot vs Quarterly Futures Analysis
================================================
Complete analysis: visualize data first, then calculate basis, APR, and statistics.
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from pathlib import Path
from datetime import datetime, timedelta
import seaborn as sns
from scipy import stats as scipy_stats
import warnings
warnings.filterwarnings('ignore')

# Set style for professional charts
plt.style.use('seaborn-v0_8-darkgrid')
sns.set_palette("husl")

class ComprehensiveBasisAnalyzer:
    """Complete spot vs futures analysis with visualization and statistics."""
    
    def __init__(self):
        self.quarterly_dir = Path("quarterly_15m_data")
        self.spot_dir = Path("spot_15m_data")
        self.output_dir = Path("comprehensive_analysis")
        self.output_dir.mkdir(exist_ok=True)
        
        # Define contracts to analyze
        self.btc_contracts = [
            'BTCUSD_230331', 'BTCUSD_230630', 'BTCUSD_230929', 'BTCUSD_231229',
            'BTCUSD_240329', 'BTCUSD_240628', 'BTCUSD_240927', 'BTCUSD_241227'
        ]
        
        self.eth_contracts = [
            'ETHUSD_230331', 'ETHUSD_230630', 'ETHUSD_230929', 'ETHUSD_231229',
            'ETHUSD_240329', 'ETHUSD_240628', 'ETHUSD_240927', 'ETHUSD_241227'
        ]
        
        print("🎯 COMPREHENSIVE BASIS ANALYZER")
        print("📊 Real data analysis with complete visualization")
        print(f"📁 Output: {self.output_dir.absolute()}")
        
    def load_spot_data(self, asset='BTC'):
        """Load spot data for an asset."""
        
        print(f"\n📊 Loading {asset} spot data...")
        
        spot_symbol = 'BTCUSDT' if asset == 'BTC' else 'ETHUSDT'
        spot_path = self.spot_dir / f"{spot_symbol}_15m/data/spot/daily/klines/{spot_symbol}/15m"
        
        if not spot_path.exists():
            print(f"❌ Spot path not found: {spot_path}")
            return None
        
        # Load all CSV files
        csv_files = sorted(list(spot_path.glob("*.csv")))
        print(f"📁 Found {len(csv_files)} spot files")
        
        if len(csv_files) == 0:
            return None
        
        # Define column names
        columns = ['open_time', 'open', 'high', 'low', 'close', 'volume',
                  'close_time', 'quote_volume', 'count', 'taker_buy_volume',
                  'taker_buy_quote_volume', 'ignore']
        
        # Load data in chunks for memory efficiency
        dfs = []
        for i, file in enumerate(csv_files):
            if i % 100 == 0:
                print(f"   Loading file {i+1}/{len(csv_files)}...")
            
            try:
                # Check if file has headers
                with open(file, 'r') as f:
                    first_line = f.readline()
                
                if 'open_time' in first_line:
                    df = pd.read_csv(file)
                else:
                    df = pd.read_csv(file, names=columns, header=None)
                
                dfs.append(df)
            except Exception as e:
                continue
        
        if len(dfs) == 0:
            return None
        
        # Combine all data
        print("   Combining data...")
        spot_data = pd.concat(dfs, ignore_index=True)
        
        # Process timestamps
        spot_data['open_time'] = pd.to_numeric(spot_data['open_time'], errors='coerce')
        spot_data = spot_data.dropna(subset=['open_time'])
        
        # Filter valid timestamps
        current_ms = datetime.now().timestamp() * 1000
        past_ms = datetime(2020, 1, 1).timestamp() * 1000
        spot_data = spot_data[(spot_data['open_time'] >= past_ms) & 
                              (spot_data['open_time'] <= current_ms)]
        
        spot_data['datetime'] = pd.to_datetime(spot_data['open_time'], unit='ms')
        spot_data = spot_data.sort_values('datetime')
        spot_data = spot_data.drop_duplicates(subset=['datetime'])
        
        # Convert price columns
        for col in ['open', 'high', 'low', 'close', 'volume']:
            spot_data[col] = pd.to_numeric(spot_data[col], errors='coerce')
        
        spot_data = spot_data.dropna(subset=['close'])
        
        # Resample to hourly for efficiency (from 15min)
        print("   Resampling to hourly...")
        spot_data = spot_data.set_index('datetime')
        spot_data = spot_data.resample('1H').agg({
            'open': 'first',
            'high': 'max',
            'low': 'min',
            'close': 'last',
            'volume': 'sum'
        }).dropna()
        spot_data = spot_data.reset_index()
        
        print(f"✅ Loaded {len(spot_data):,} hourly {asset} spot records")
        print(f"📅 Range: {spot_data['datetime'].min()} to {spot_data['datetime'].max()}")
        print(f"💰 Price range: ${spot_data['close'].min():,.2f} - ${spot_data['close'].max():,.2f}")
        
        return spot_data
    
    def load_futures_data(self, contract):
        """Load futures data for a specific contract."""
        
        print(f"📊 Loading {contract}...")
        
        futures_path = self.quarterly_dir / f"{contract}_15m/data/futures/cm/daily/klines/{contract}/15m"
        
        if not futures_path.exists():
            print(f"❌ Futures path not found: {futures_path}")
            return None
        
        csv_files = sorted(list(futures_path.glob("*.csv")))
        print(f"   Found {len(csv_files)} files")
        
        if len(csv_files) == 0:
            return None
        
        dfs = []
        for file in csv_files:
            try:
                df = pd.read_csv(file)
                dfs.append(df)
            except:
                continue
        
        if len(dfs) == 0:
            return None
        
        futures_data = pd.concat(dfs, ignore_index=True)
        futures_data['datetime'] = pd.to_datetime(futures_data['open_time'], unit='ms')
        futures_data = futures_data.sort_values('datetime')
        futures_data = futures_data.drop_duplicates(subset=['datetime'])
        
        # Convert price columns
        for col in ['open', 'high', 'low', 'close', 'volume']:
            futures_data[col] = pd.to_numeric(futures_data[col], errors='coerce')
        
        futures_data = futures_data.dropna(subset=['close'])
        
        # Resample to hourly
        futures_data = futures_data.set_index('datetime')
        futures_data = futures_data.resample('1H').agg({
            'open': 'first',
            'high': 'max',
            'low': 'min',
            'close': 'last',
            'volume': 'sum'
        }).dropna()
        futures_data = futures_data.reset_index()
        
        # Add expiry date
        date_part = contract.split('_')[1]
        year = 2000 + int(date_part[:2])
        month = int(date_part[2:4])
        day = int(date_part[4:6])
        expiry = datetime(year, month, day)
        futures_data['expiry'] = expiry
        futures_data['contract'] = contract
        
        print(f"   ✅ Loaded {len(futures_data):,} hourly records")
        print(f"   📅 Expiry: {expiry.strftime('%Y-%m-%d')}")
        
        return futures_data
    
    def visualize_spot_and_futures(self, asset='BTC'):
        """Create comprehensive visualization of spot and futures data."""
        
        print(f"\n📈 VISUALIZING {asset} SPOT AND FUTURES DATA")
        print("=" * 60)
        
        # Load spot data
        spot_data = self.load_spot_data(asset)
        if spot_data is None:
            print(f"❌ Could not load {asset} spot data")
            return None
        
        # Load futures data
        contracts = self.btc_contracts if asset == 'BTC' else self.eth_contracts
        futures_data = {}
        
        for contract in contracts:
            data = self.load_futures_data(contract)
            if data is not None:
                futures_data[contract] = data
        
        if len(futures_data) == 0:
            print(f"❌ No futures data loaded for {asset}")
            return None
        
        print(f"\n✅ Loaded {len(futures_data)} {asset} futures contracts")
        
        # Create comprehensive visualization
        fig = plt.figure(figsize=(20, 16))
        gs = fig.add_gridspec(4, 2, height_ratios=[2, 2, 1.5, 1.5], hspace=0.3, wspace=0.2)
        
        # Color palette
        colors = plt.cm.viridis(np.linspace(0, 1, len(futures_data)))
        
        # 1. Spot Price Evolution
        ax1 = fig.add_subplot(gs[0, :])
        ax1.plot(spot_data['datetime'], spot_data['close'], 
                color='red', linewidth=2, label=f'{asset} Spot', alpha=0.9)
        ax1.set_title(f'{asset} Spot Price Evolution (15m resampled to 1H)', 
                     fontsize=14, fontweight='bold')
        ax1.set_ylabel('Price (USD)', fontweight='bold')
        ax1.legend()
        ax1.grid(True, alpha=0.3)
        ax1.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
        ax1.xaxis.set_major_locator(mdates.MonthLocator(interval=3))
        
        # 2. All Futures Contracts
        ax2 = fig.add_subplot(gs[1, :])
        for i, (contract, data) in enumerate(futures_data.items()):
            expiry = data['expiry'].iloc[0]
            label = f"{contract.split('_')[1]} (Exp: {expiry.strftime('%b %Y')})"
            ax2.plot(data['datetime'], data['close'], 
                    color=colors[i], linewidth=1.5, label=label, alpha=0.8)
        
        ax2.set_title(f'{asset} Quarterly Futures Price Evolution', 
                     fontsize=14, fontweight='bold')
        ax2.set_ylabel('Price (USD)', fontweight='bold')
        ax2.legend(bbox_to_anchor=(1.05, 1), loc='upper left', fontsize=9)
        ax2.grid(True, alpha=0.3)
        ax2.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
        ax2.xaxis.set_major_locator(mdates.MonthLocator(interval=3))
        
        # 3. Spot vs Futures Overlay (recent period)
        ax3 = fig.add_subplot(gs[2, :])
        
        # Get recent data (last 6 months)
        recent_cutoff = spot_data['datetime'].max() - pd.Timedelta(days=180)
        recent_spot = spot_data[spot_data['datetime'] >= recent_cutoff]
        
        # Plot recent spot
        ax3.plot(recent_spot['datetime'], recent_spot['close'], 
                color='red', linewidth=2, label=f'{asset} Spot', alpha=0.9)
        
        # Plot recent futures
        for i, (contract, data) in enumerate(futures_data.items()):
            recent_futures = data[data['datetime'] >= recent_cutoff]
            if len(recent_futures) > 0:
                ax3.plot(recent_futures['datetime'], recent_futures['close'], 
                        color=colors[i], linewidth=1, 
                        label=contract.split('_')[1], alpha=0.7)
        
        ax3.set_title(f'{asset} Spot vs Futures - Recent 6 Months Overlay', 
                     fontsize=14, fontweight='bold')
        ax3.set_ylabel('Price (USD)', fontweight='bold')
        ax3.legend(fontsize=9)
        ax3.grid(True, alpha=0.3)
        ax3.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
        
        # 4. Volume Analysis
        ax4 = fig.add_subplot(gs[3, 0])
        
        # Spot volume
        monthly_spot_volume = spot_data.set_index('datetime').resample('M')['volume'].sum()
        ax4.bar(monthly_spot_volume.index, monthly_spot_volume.values, 
               width=20, alpha=0.7, color='red', label='Spot')
        
        ax4.set_title(f'{asset} Monthly Volume', fontweight='bold')
        ax4.set_ylabel('Volume', fontweight='bold')
        ax4.legend()
        ax4.grid(True, alpha=0.3)
        ax4.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
        plt.setp(ax4.xaxis.get_majorticklabels(), rotation=45)
        
        # 5. Contract Summary Stats
        ax5 = fig.add_subplot(gs[3, 1])
        ax5.axis('off')
        
        summary_text = f"📊 {asset} DATA SUMMARY\n\n"
        summary_text += f"SPOT DATA:\n"
        summary_text += f"• Records: {len(spot_data):,}\n"
        summary_text += f"• Range: {spot_data['datetime'].min().strftime('%Y-%m-%d')} to "
        summary_text += f"{spot_data['datetime'].max().strftime('%Y-%m-%d')}\n"
        summary_text += f"• Price Range: ${spot_data['close'].min():,.0f} - ${spot_data['close'].max():,.0f}\n\n"
        
        summary_text += f"FUTURES CONTRACTS:\n"
        for contract, data in futures_data.items():
            summary_text += f"• {contract.split('_')[1]}: {len(data):,} records, "
            summary_text += f"Exp: {data['expiry'].iloc[0].strftime('%Y-%m-%d')}\n"
        
        ax5.text(0.05, 0.95, summary_text, transform=ax5.transAxes,
                fontsize=11, verticalalignment='top', fontweight='bold',
                bbox=dict(boxstyle='round,pad=0.5', facecolor='lightblue', alpha=0.8))
        
        # Format all date axes
        for ax in [ax1, ax2, ax3]:
            plt.setp(ax.xaxis.get_majorticklabels(), rotation=45, ha='right')
        
        plt.suptitle(f'{asset} Comprehensive Spot vs Futures Data Visualization', 
                    fontsize=16, fontweight='bold', y=1.02)
        
        # Save
        filename = f"{asset.lower()}_spot_futures_visualization.png"
        filepath = self.output_dir / filename
        plt.savefig(filepath, dpi=300, bbox_inches='tight', facecolor='white')
        plt.close()
        
        print(f"💾 Saved visualization: {filename}")
        
        return spot_data, futures_data
    
    def calculate_basis_and_apr(self, spot_data, futures_data):
        """Calculate basis and APR for all contracts."""
        
        print("\n🧮 CALCULATING BASIS AND APR")
        print("=" * 60)
        
        basis_results = {}
        
        for contract, fut_data in futures_data.items():
            print(f"\n📊 Processing {contract}...")
            
            # Merge spot and futures data
            merged = pd.merge(spot_data[['datetime', 'close']], 
                            fut_data[['datetime', 'close', 'expiry']],
                            on='datetime', suffixes=('_spot', '_futures'))
            
            if len(merged) == 0:
                print(f"   ❌ No overlapping data")
                continue
            
            # Calculate basis
            merged['basis'] = merged['close_futures'] - merged['close_spot']
            merged['basis_pct'] = (merged['basis'] / merged['close_spot']) * 100
            
            # Calculate time to expiry
            merged['days_to_expiry'] = (merged['expiry'] - merged['datetime']).dt.days
            merged['years_to_expiry'] = merged['days_to_expiry'] / 365.25
            
            # Filter valid periods (must have positive time to expiry)
            merged = merged[(merged['days_to_expiry'] > 0) & 
                          (merged['years_to_expiry'] > 0.001)]
            
            if len(merged) == 0:
                print(f"   ❌ No valid data after filtering")
                continue
            
            # Calculate annualized APR
            merged['apr'] = ((merged['close_futures'] / merged['close_spot'] - 1) / 
                           merged['years_to_expiry']) * 100
            
            # Filter extreme outliers
            merged = merged[merged['apr'].abs() < 500]
            
            if len(merged) == 0:
                print(f"   ❌ No valid APR data")
                continue
            
            merged['contract'] = contract
            basis_results[contract] = merged
            
            # Print statistics
            print(f"   ✅ {len(merged):,} data points")
            print(f"   📊 Basis: ${merged['basis'].mean():.2f} avg (${merged['basis'].min():.2f} to ${merged['basis'].max():.2f})")
            print(f"   📈 APR: {merged['apr'].mean():.2f}% avg ({merged['apr'].min():.1f}% to {merged['apr'].max():.1f}%)")
            print(f"   💰 Profitable (>3%): {(merged['apr'] > 3).mean()*100:.1f}% of time")
        
        return basis_results
    
    def create_basis_apr_analysis(self, asset, basis_results):
        """Create comprehensive basis and APR analysis charts."""
        
        print(f"\n📊 Creating {asset} basis/APR analysis...")
        
        if len(basis_results) == 0:
            print("❌ No basis data to analyze")
            return None
        
        # Create figure
        fig = plt.figure(figsize=(20, 18))
        gs = fig.add_gridspec(5, 2, height_ratios=[2, 2, 1.5, 1.5, 1], hspace=0.3, wspace=0.25)
        
        colors = plt.cm.coolwarm(np.linspace(0, 1, len(basis_results)))
        
        # 1. Basis Evolution
        ax1 = fig.add_subplot(gs[0, :])
        for i, (contract, data) in enumerate(basis_results.items()):
            ax1.plot(data['datetime'], data['basis'], 
                    color=colors[i], linewidth=1.5, 
                    label=contract.split('_')[1], alpha=0.8)
        
        ax1.axhline(y=0, color='black', linestyle='--', alpha=0.5, linewidth=1)
        ax1.set_title(f'{asset} Basis Evolution (Futures - Spot)', 
                     fontsize=14, fontweight='bold')
        ax1.set_ylabel('Basis (USD)', fontweight='bold')
        ax1.legend(ncol=4, fontsize=9)
        ax1.grid(True, alpha=0.3)
        
        # 2. APR Evolution
        ax2 = fig.add_subplot(gs[1, :])
        for i, (contract, data) in enumerate(basis_results.items()):
            ax2.plot(data['datetime'], data['apr'], 
                    color=colors[i], linewidth=1.5, 
                    label=contract.split('_')[1], alpha=0.8)
        
        # Add reference lines
        ax2.axhline(y=0, color='black', linestyle='--', alpha=0.5, linewidth=1)
        ax2.axhline(y=5, color='green', linestyle='--', alpha=0.3, linewidth=1, label='5% APR')
        ax2.axhline(y=10, color='orange', linestyle='--', alpha=0.3, linewidth=1, label='10% APR')
        ax2.axhline(y=20, color='red', linestyle='--', alpha=0.3, linewidth=1, label='20% APR')
        
        ax2.set_title(f'{asset} Annualized APR from Cash-Carry', 
                     fontsize=14, fontweight='bold')
        ax2.set_ylabel('APR (%)', fontweight='bold')
        ax2.legend(ncol=5, fontsize=9)
        ax2.grid(True, alpha=0.3)
        
        # 3. APR Distribution (Violin Plot)
        ax3 = fig.add_subplot(gs[2, 0])
        apr_data = [data['apr'].values for data in basis_results.values()]
        labels = [contract.split('_')[1] for contract in basis_results.keys()]
        
        parts = ax3.violinplot(apr_data, positions=range(len(apr_data)), 
                               widths=0.7, showmeans=True, showmedians=True)
        
        for i, pc in enumerate(parts['bodies']):
            pc.set_facecolor(colors[i])
            pc.set_alpha(0.7)
        
        ax3.set_xticks(range(len(labels)))
        ax3.set_xticklabels(labels, rotation=45)
        ax3.set_title(f'{asset} APR Distribution by Contract', fontweight='bold')
        ax3.set_ylabel('APR (%)', fontweight='bold')
        ax3.grid(True, alpha=0.3)
        
        # 4. APR vs Days to Expiry
        ax4 = fig.add_subplot(gs[2, 1])
        for i, (contract, data) in enumerate(basis_results.items()):
            ax4.scatter(data['days_to_expiry'], data['apr'], 
                       color=colors[i], alpha=0.5, s=5, 
                       label=contract.split('_')[1])
        
        ax4.set_title(f'{asset} APR vs Time to Expiry', fontweight='bold')
        ax4.set_xlabel('Days to Expiry', fontweight='bold')
        ax4.set_ylabel('APR (%)', fontweight='bold')
        ax4.legend(fontsize=8)
        ax4.grid(True, alpha=0.3)
        
        # 5. Statistical Heatmap
        ax5 = fig.add_subplot(gs[3, :])
        
        # Calculate statistics for each contract
        stats_data = []
        stat_labels = ['Mean APR', 'Median APR', 'Std APR', 'Sharpe', 
                      'Max APR', 'Min APR', '% > 3%', '% > 10%']
        
        for contract, data in basis_results.items():
            stats = [
                data['apr'].mean(),
                data['apr'].median(),
                data['apr'].std(),
                data['apr'].mean() / data['apr'].std() if data['apr'].std() > 0 else 0,
                data['apr'].max(),
                data['apr'].min(),
                (data['apr'] > 3).mean() * 100,
                (data['apr'] > 10).mean() * 100
            ]
            stats_data.append(stats)
        
        # Create heatmap
        stats_array = np.array(stats_data).T
        im = ax5.imshow(stats_array, cmap='RdYlGn', aspect='auto')
        
        ax5.set_xticks(range(len(basis_results)))
        ax5.set_xticklabels([c.split('_')[1] for c in basis_results.keys()])
        ax5.set_yticks(range(len(stat_labels)))
        ax5.set_yticklabels(stat_labels)
        
        # Add text annotations
        for i in range(len(stat_labels)):
            for j in range(len(basis_results)):
                text = ax5.text(j, i, f'{stats_array[i, j]:.1f}',
                              ha="center", va="center", color="black", fontsize=9)
        
        ax5.set_title(f'{asset} Statistical Metrics Heatmap', fontweight='bold')
        plt.colorbar(im, ax=ax5, orientation='horizontal', pad=0.1)
        
        # 6. Summary Statistics
        ax6 = fig.add_subplot(gs[4, :])
        ax6.axis('off')
        
        # Calculate overall statistics
        all_data = pd.concat(list(basis_results.values()))
        
        summary = f"""📊 {asset} COMPREHENSIVE STATISTICS
        
OVERALL METRICS:
• Total Data Points: {len(all_data):,}
• Average APR: {all_data['apr'].mean():.2f}%
• Median APR: {all_data['apr'].median():.2f}%
• Standard Deviation: {all_data['apr'].std():.2f}%
• Sharpe Ratio: {(all_data['apr'].mean() / all_data['apr'].std()):.2f}

PROFITABILITY ANALYSIS:
• Positive APR: {(all_data['apr'] > 0).mean()*100:.1f}% of time
• APR > 3%: {(all_data['apr'] > 3).mean()*100:.1f}% of time
• APR > 5%: {(all_data['apr'] > 5).mean()*100:.1f}% of time
• APR > 10%: {(all_data['apr'] > 10).mean()*100:.1f}% of time
• APR > 20%: {(all_data['apr'] > 20).mean()*100:.1f}% of time

RISK METRICS:
• Maximum APR: {all_data['apr'].max():.1f}%
• Minimum APR: {all_data['apr'].min():.1f}%
• 95th Percentile: {all_data['apr'].quantile(0.95):.1f}%
• 5th Percentile: {all_data['apr'].quantile(0.05):.1f}%
• Skewness: {scipy_stats.skew(all_data['apr']):.2f}
• Kurtosis: {scipy_stats.kurtosis(all_data['apr']):.2f}

BASIS STATISTICS:
• Average Basis: ${all_data['basis'].mean():.2f}
• Maximum Basis: ${all_data['basis'].max():.2f}
• Minimum Basis: ${all_data['basis'].min():.2f}
• Positive Basis: {(all_data['basis'] > 0).mean()*100:.1f}% of time"""
        
        ax6.text(0.5, 0.5, summary, transform=ax6.transAxes,
                fontsize=10, ha='center', va='center', fontweight='bold',
                bbox=dict(boxstyle='round,pad=0.5', facecolor='lightgreen', alpha=0.8))
        
        # Format date axes
        for ax in [ax1, ax2]:
            ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
            ax.xaxis.set_major_locator(mdates.MonthLocator(interval=3))
            plt.setp(ax.xaxis.get_majorticklabels(), rotation=45, ha='right')
        
        plt.suptitle(f'{asset} Comprehensive Basis & APR Analysis', 
                    fontsize=16, fontweight='bold', y=1.01)
        
        # Save
        filename = f"{asset.lower()}_basis_apr_analysis.png"
        filepath = self.output_dir / filename
        plt.savefig(filepath, dpi=300, bbox_inches='tight', facecolor='white')
        plt.close()
        
        print(f"💾 Saved analysis: {filename}")
        
        return filepath
    
    def run_complete_analysis(self):
        """Run complete analysis for both BTC and ETH."""
        
        print("\n" + "="*70)
        print("🎯 RUNNING COMPLETE SPOT VS FUTURES ANALYSIS")
        print("="*70)
        
        results = {}
        
        for asset in ['BTC', 'ETH']:
            print(f"\n{'='*30} {asset} ANALYSIS {'='*30}")
            
            # Step 1: Visualize spot and futures data
            spot_futures_data = self.visualize_spot_and_futures(asset)
            
            if spot_futures_data is None:
                print(f"❌ Could not complete {asset} visualization")
                continue
            
            spot_data, futures_data = spot_futures_data
            
            # Step 2: Calculate basis and APR
            basis_results = self.calculate_basis_and_apr(spot_data, futures_data)
            
            if len(basis_results) == 0:
                print(f"❌ No basis results for {asset}")
                continue
            
            # Step 3: Create comprehensive analysis
            analysis_path = self.create_basis_apr_analysis(asset, basis_results)
            
            # Store results
            results[asset] = {
                'spot_data': spot_data,
                'futures_data': futures_data,
                'basis_results': basis_results,
                'analysis_path': analysis_path
            }
            
            print(f"\n✅ {asset} ANALYSIS COMPLETE")
            
            # Print summary
            all_basis = pd.concat(list(basis_results.values()))
            print(f"📊 Summary:")
            print(f"   • Contracts analyzed: {len(basis_results)}")
            print(f"   • Total data points: {len(all_basis):,}")
            print(f"   • Average APR: {all_basis['apr'].mean():.2f}%")
            print(f"   • Profitable opportunities (>3%): {(all_basis['apr'] > 3).mean()*100:.1f}%")
        
        return results

def main():
    """Main execution."""
    
    print("🚀 COMPREHENSIVE BASIS ANALYSIS")
    print("📊 Complete visualization and quantitative analysis")
    print("🎯 Real data from Binance spot and quarterly futures")
    
    analyzer = ComprehensiveBasisAnalyzer()
    results = analyzer.run_complete_analysis()
    
    if results:
        print("\n" + "="*70)
        print("🎉 ANALYSIS COMPLETE!")
        print("="*70)
        
        for asset, data in results.items():
            print(f"\n📊 {asset} Results:")
            print(f"   • Spot records: {len(data['spot_data']):,}")
            print(f"   • Futures contracts: {len(data['futures_data'])}")
            print(f"   • Basis calculations: {len(data['basis_results'])}")
            
            all_basis = pd.concat(list(data['basis_results'].values()))
            print(f"   • Average APR: {all_basis['apr'].mean():.2f}%")
            print(f"   • Max APR observed: {all_basis['apr'].max():.1f}%")
        
        print(f"\n📁 All charts saved to: {analyzer.output_dir.absolute()}")
        print("✅ Ready for systematic cash-carry trading strategies!")
    else:
        print("\n❌ Analysis could not be completed")

if __name__ == "__main__":
    main()