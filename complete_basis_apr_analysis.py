#!/usr/bin/env python3
"""
Complete Basis & APR Analysis with Proper Data Alignment
========================================================
Ensures overlapping data for both BTC and ETH, creates comprehensive charts.
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import matplotlib.gridspec as gridspec
from pathlib import Path
from datetime import datetime, timedelta
import seaborn as sns
from scipy import stats as scipy_stats
import warnings
warnings.filterwarnings('ignore')

# Professional styling
plt.style.use('seaborn-v0_8-whitegrid')
sns.set_palette("husl")

class CompleteBasisAPRAnalyzer:
    """Complete basis and APR analysis with proper data handling."""
    
    def __init__(self):
        self.quarterly_dir = Path("quarterly_15m_data")
        self.spot_dir = Path("spot_15m_data")
        self.output_dir = Path("complete_basis_analysis")
        self.output_dir.mkdir(exist_ok=True)
        
        print("🎯 COMPLETE BASIS & APR ANALYZER")
        print("📊 Ensuring proper data overlap for accurate calculations")
        print(f"📁 Output: {self.output_dir.absolute()}")
    
    def load_and_align_data(self, asset='BTC'):
        """Load and align spot and futures data with proper overlap."""
        
        print(f"\n{'='*60}")
        print(f"📊 LOADING AND ALIGNING {asset} DATA")
        print(f"{'='*60}")
        
        # Load spot data
        spot_symbol = 'BTCUSDT' if asset == 'BTC' else 'ETHUSDT'
        spot_path = self.spot_dir / f"{spot_symbol}_15m/data/spot/daily/klines/{spot_symbol}/15m"
        
        if not spot_path.exists():
            print(f"❌ Spot path not found")
            return None, None
        
        # Load all spot files
        spot_files = sorted(list(spot_path.glob("*.csv")))
        print(f"📁 Found {len(spot_files)} spot files")
        
        # Load spot data with proper columns
        columns = ['open_time', 'open', 'high', 'low', 'close', 'volume',
                  'close_time', 'quote_volume', 'count', 'taker_buy_volume',
                  'taker_buy_quote_volume', 'ignore']
        
        spot_dfs = []
        for file in spot_files:
            try:
                with open(file, 'r') as f:
                    first_line = f.readline()
                
                if 'open_time' in first_line:
                    df = pd.read_csv(file)
                else:
                    df = pd.read_csv(file, names=columns, header=None)
                
                # Parse the date from filename for filtering
                filename = file.stem
                date_part = filename.split('-')[-3:]  # Get YYYY-MM-DD
                if len(date_part) == 3:
                    file_date = f"{date_part[0]}-{date_part[1]}-{date_part[2]}"
                    df['file_date'] = file_date
                
                spot_dfs.append(df)
            except:
                continue
        
        if len(spot_dfs) == 0:
            return None, None
        
        spot_data = pd.concat(spot_dfs, ignore_index=True)
        
        # Process timestamps
        spot_data['open_time'] = pd.to_numeric(spot_data['open_time'], errors='coerce')
        spot_data = spot_data.dropna(subset=['open_time'])
        
        # Filter valid timestamps
        current_ms = datetime.now().timestamp() * 1000
        past_ms = datetime(2020, 1, 1).timestamp() * 1000
        spot_data = spot_data[(spot_data['open_time'] >= past_ms) & 
                              (spot_data['open_time'] <= current_ms)]
        
        spot_data['datetime'] = pd.to_datetime(spot_data['open_time'], unit='ms')
        spot_data['close'] = pd.to_numeric(spot_data['close'], errors='coerce')
        spot_data = spot_data.dropna(subset=['close'])
        
        # Sort and remove duplicates
        spot_data = spot_data.sort_values('datetime')
        spot_data = spot_data.drop_duplicates(subset=['datetime'])
        
        print(f"✅ Loaded {len(spot_data):,} spot records")
        print(f"📅 Spot range: {spot_data['datetime'].min()} to {spot_data['datetime'].max()}")
        
        # Load futures contracts
        if asset == 'BTC':
            contracts = ['BTCUSD_230331', 'BTCUSD_230630', 'BTCUSD_230929', 'BTCUSD_231229',
                        'BTCUSD_240329', 'BTCUSD_240628', 'BTCUSD_240927', 'BTCUSD_241227']
        else:
            contracts = ['ETHUSD_230331', 'ETHUSD_230630', 'ETHUSD_230929', 'ETHUSD_231229',
                        'ETHUSD_240329', 'ETHUSD_240628', 'ETHUSD_240927', 'ETHUSD_241227']
        
        futures_data = {}
        
        for contract in contracts:
            futures_path = self.quarterly_dir / f"{contract}_15m/data/futures/cm/daily/klines/{contract}/15m"
            
            if not futures_path.exists():
                continue
            
            futures_files = sorted(list(futures_path.glob("*.csv")))
            
            if len(futures_files) == 0:
                continue
            
            futures_dfs = []
            for file in futures_files:
                try:
                    df = pd.read_csv(file)
                    futures_dfs.append(df)
                except:
                    continue
            
            if len(futures_dfs) == 0:
                continue
            
            futures_df = pd.concat(futures_dfs, ignore_index=True)
            futures_df['datetime'] = pd.to_datetime(futures_df['open_time'], unit='ms')
            futures_df['close'] = pd.to_numeric(futures_df['close'], errors='coerce')
            futures_df = futures_df.dropna(subset=['close'])
            
            # Sort and remove duplicates
            futures_df = futures_df.sort_values('datetime')
            futures_df = futures_df.drop_duplicates(subset=['datetime'])
            
            # Add expiry
            date_part = contract.split('_')[1]
            year = 2000 + int(date_part[:2])
            month = int(date_part[2:4])
            day = int(date_part[4:6])
            expiry = datetime(year, month, day)
            futures_df['expiry'] = expiry
            futures_df['contract'] = contract
            
            futures_data[contract] = futures_df
            
            print(f"✅ {contract}: {len(futures_df):,} records, "
                  f"range: {futures_df['datetime'].min()} to {futures_df['datetime'].max()}")
        
        return spot_data, futures_data
    
    def calculate_basis_apr_with_overlap(self, spot_data, futures_data, asset='BTC'):
        """Calculate basis and APR ensuring proper data overlap."""
        
        print(f"\n📊 CALCULATING BASIS & APR FOR {asset}")
        print("="*60)
        
        basis_results = {}
        
        for contract, fut_data in futures_data.items():
            # Find overlapping time period
            start_date = max(spot_data['datetime'].min(), fut_data['datetime'].min())
            end_date = min(spot_data['datetime'].max(), fut_data['datetime'].max())
            
            # Filter to overlapping period
            spot_overlap = spot_data[(spot_data['datetime'] >= start_date) & 
                                    (spot_data['datetime'] <= end_date)].copy()
            fut_overlap = fut_data[(fut_data['datetime'] >= start_date) & 
                                  (fut_data['datetime'] <= end_date)].copy()
            
            if len(spot_overlap) == 0 or len(fut_overlap) == 0:
                print(f"❌ {contract}: No overlapping period")
                continue
            
            # Resample both to hourly for alignment
            spot_hourly = spot_overlap.set_index('datetime').resample('1H').agg({
                'close': 'last'
            }).dropna()
            
            fut_hourly = fut_overlap.set_index('datetime').resample('1H').agg({
                'close': 'last',
                'expiry': 'first'
            }).dropna()
            
            # Merge on index
            merged = pd.merge(spot_hourly, fut_hourly, 
                            left_index=True, right_index=True,
                            suffixes=('_spot', '_futures'))
            
            if len(merged) == 0:
                print(f"❌ {contract}: No data after merge")
                continue
            
            merged = merged.reset_index()
            
            # Calculate basis
            merged['basis'] = merged['close_futures'] - merged['close_spot']
            merged['basis_pct'] = (merged['basis'] / merged['close_spot']) * 100
            
            # Calculate time to expiry
            merged['days_to_expiry'] = (merged['expiry'] - merged['datetime']).dt.days
            merged['years_to_expiry'] = merged['days_to_expiry'] / 365.25
            
            # Filter for valid time periods
            merged = merged[(merged['days_to_expiry'] > 0) & 
                          (merged['days_to_expiry'] < 400)]
            
            if len(merged) == 0:
                print(f"❌ {contract}: No valid time periods")
                continue
            
            # Calculate APR
            merged['apr'] = ((merged['close_futures'] / merged['close_spot'] - 1) / 
                           merged['years_to_expiry']) * 100
            
            # Filter extreme values
            merged = merged[merged['apr'].abs() < 500]
            
            if len(merged) == 0:
                print(f"❌ {contract}: No valid APR data")
                continue
            
            merged['contract'] = contract
            basis_results[contract] = merged
            
            print(f"✅ {contract}:")
            print(f"   • Data points: {len(merged):,}")
            print(f"   • Overlap period: {merged['datetime'].min()} to {merged['datetime'].max()}")
            print(f"   • Avg Basis: ${merged['basis'].mean():.2f}")
            print(f"   • Avg APR: {merged['apr'].mean():.2f}%")
            print(f"   • APR range: {merged['apr'].min():.1f}% to {merged['apr'].max():.1f}%")
            print(f"   • Profitable (>3%): {(merged['apr'] > 3).mean()*100:.1f}%")
        
        return basis_results
    
    def create_comprehensive_basis_apr_charts(self, asset, basis_results):
        """Create comprehensive basis and APR charts."""
        
        if len(basis_results) == 0:
            print(f"❌ No basis data to chart for {asset}")
            return None
        
        print(f"\n📊 Creating comprehensive {asset} basis/APR charts...")
        
        # Create large figure with multiple subplots
        fig = plt.figure(figsize=(24, 20))
        gs = gridspec.GridSpec(6, 3, height_ratios=[2, 2, 1.5, 1.5, 1.5, 1], 
                              hspace=0.35, wspace=0.3)
        
        # Color scheme
        colors = plt.cm.tab10(np.linspace(0, 1, len(basis_results)))
        
        # 1. BASIS TIME SERIES
        ax1 = fig.add_subplot(gs[0, :])
        for i, (contract, data) in enumerate(basis_results.items()):
            ax1.plot(data['datetime'], data['basis'], 
                    color=colors[i], linewidth=1.5, 
                    label=contract.split('_')[1], alpha=0.8)
        
        ax1.axhline(y=0, color='red', linestyle='--', alpha=0.5, linewidth=1)
        ax1.set_title(f'{asset} Basis Evolution (Futures - Spot) in USD', 
                     fontsize=14, fontweight='bold')
        ax1.set_ylabel('Basis (USD)', fontweight='bold')
        ax1.legend(ncol=4, loc='upper left', fontsize=9)
        ax1.grid(True, alpha=0.3)
        ax1.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
        
        # 2. APR TIME SERIES
        ax2 = fig.add_subplot(gs[1, :])
        for i, (contract, data) in enumerate(basis_results.items()):
            ax2.plot(data['datetime'], data['apr'], 
                    color=colors[i], linewidth=1.5, 
                    label=contract.split('_')[1], alpha=0.8)
        
        # Reference lines
        ax2.axhline(y=0, color='red', linestyle='--', alpha=0.5, linewidth=1)
        ax2.axhline(y=5, color='green', linestyle='--', alpha=0.3, linewidth=1)
        ax2.axhline(y=10, color='orange', linestyle='--', alpha=0.3, linewidth=1)
        ax2.axhline(y=20, color='purple', linestyle='--', alpha=0.3, linewidth=1)
        
        ax2.set_title(f'{asset} Annualized APR from Cash-Carry', 
                     fontsize=14, fontweight='bold')
        ax2.set_ylabel('APR (%)', fontweight='bold')
        ax2.legend(ncol=4, loc='upper left', fontsize=9)
        ax2.grid(True, alpha=0.3)
        ax2.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
        
        # 3. BASIS PERCENTAGE
        ax3 = fig.add_subplot(gs[2, 0])
        for i, (contract, data) in enumerate(basis_results.items()):
            ax3.plot(data['datetime'], data['basis_pct'], 
                    color=colors[i], linewidth=1, 
                    label=contract.split('_')[1], alpha=0.7)
        
        ax3.axhline(y=0, color='red', linestyle='--', alpha=0.5)
        ax3.set_title(f'{asset} Basis as % of Spot', fontweight='bold')
        ax3.set_ylabel('Basis (%)', fontweight='bold')
        ax3.legend(fontsize=8)
        ax3.grid(True, alpha=0.3)
        
        # 4. APR DISTRIBUTION (Box Plot)
        ax4 = fig.add_subplot(gs[2, 1])
        apr_data = [data['apr'].values for data in basis_results.values()]
        labels = [contract.split('_')[1] for contract in basis_results.keys()]
        
        bp = ax4.boxplot(apr_data, labels=labels, patch_artist=True)
        for patch, color in zip(bp['boxes'], colors):
            patch.set_facecolor(color)
            patch.set_alpha(0.7)
        
        ax4.axhline(y=0, color='red', linestyle='--', alpha=0.5)
        ax4.axhline(y=5, color='green', linestyle='--', alpha=0.3)
        ax4.set_title(f'{asset} APR Distribution', fontweight='bold')
        ax4.set_ylabel('APR (%)', fontweight='bold')
        ax4.tick_params(axis='x', rotation=45)
        ax4.grid(True, alpha=0.3)
        
        # 5. APR HISTOGRAM
        ax5 = fig.add_subplot(gs[2, 2])
        all_apr = pd.concat([data['apr'] for data in basis_results.values()])
        ax5.hist(all_apr, bins=50, alpha=0.7, color='blue', edgecolor='black')
        ax5.axvline(x=all_apr.mean(), color='red', linestyle='--', 
                   label=f'Mean: {all_apr.mean():.1f}%')
        ax5.axvline(x=all_apr.median(), color='green', linestyle='--',
                   label=f'Median: {all_apr.median():.1f}%')
        ax5.set_title(f'{asset} Overall APR Distribution', fontweight='bold')
        ax5.set_xlabel('APR (%)', fontweight='bold')
        ax5.set_ylabel('Frequency', fontweight='bold')
        ax5.legend()
        ax5.grid(True, alpha=0.3)
        
        # 6. APR vs DAYS TO EXPIRY
        ax6 = fig.add_subplot(gs[3, 0])
        for i, (contract, data) in enumerate(basis_results.items()):
            ax6.scatter(data['days_to_expiry'], data['apr'], 
                       color=colors[i], alpha=0.5, s=3, 
                       label=contract.split('_')[1])
        
        ax6.set_title(f'{asset} APR vs Time to Expiry', fontweight='bold')
        ax6.set_xlabel('Days to Expiry', fontweight='bold')
        ax6.set_ylabel('APR (%)', fontweight='bold')
        ax6.legend(fontsize=8, markerscale=3)
        ax6.grid(True, alpha=0.3)
        
        # 7. ROLLING AVERAGE APR
        ax7 = fig.add_subplot(gs[3, 1])
        window = 24 * 7  # 7-day rolling average (hourly data)
        for i, (contract, data) in enumerate(basis_results.items()):
            rolling_apr = data.set_index('datetime')['apr'].rolling(window=window, min_periods=1).mean()
            ax7.plot(rolling_apr.index, rolling_apr.values, 
                    color=colors[i], linewidth=2, 
                    label=contract.split('_')[1], alpha=0.8)
        
        ax7.axhline(y=0, color='red', linestyle='--', alpha=0.5)
        ax7.axhline(y=5, color='green', linestyle='--', alpha=0.3)
        ax7.set_title(f'{asset} 7-Day Rolling Average APR', fontweight='bold')
        ax7.set_ylabel('APR (%)', fontweight='bold')
        ax7.legend(fontsize=8)
        ax7.grid(True, alpha=0.3)
        
        # 8. PROFITABILITY ANALYSIS
        ax8 = fig.add_subplot(gs[3, 2])
        thresholds = [0, 3, 5, 10, 15, 20]
        profitability_data = []
        
        for contract, data in basis_results.items():
            prof_percentages = []
            for threshold in thresholds:
                pct = (data['apr'] > threshold).mean() * 100
                prof_percentages.append(pct)
            profitability_data.append(prof_percentages)
        
        x = np.arange(len(thresholds))
        width = 0.8 / len(basis_results)
        
        for i, (contract, prof_data) in enumerate(zip(basis_results.keys(), profitability_data)):
            offset = (i - len(basis_results)/2) * width
            ax8.bar(x + offset, prof_data, width, 
                   label=contract.split('_')[1], 
                   color=colors[i], alpha=0.8)
        
        ax8.set_xlabel('APR Threshold (%)', fontweight='bold')
        ax8.set_ylabel('% of Time Above Threshold', fontweight='bold')
        ax8.set_title(f'{asset} Profitability Analysis', fontweight='bold')
        ax8.set_xticks(x)
        ax8.set_xticklabels([f'>{t}%' for t in thresholds])
        ax8.legend(fontsize=8)
        ax8.grid(True, alpha=0.3)
        
        # 9. CORRELATION MATRIX
        ax9 = fig.add_subplot(gs[4, 0])
        
        # Create correlation matrix of APRs
        apr_matrix = pd.DataFrame()
        for contract, data in basis_results.items():
            apr_series = data.set_index('datetime')['apr']
            apr_matrix[contract.split('_')[1]] = apr_series
        
        # Calculate correlation
        corr_matrix = apr_matrix.corr()
        
        # Plot heatmap
        im = ax9.imshow(corr_matrix, cmap='coolwarm', aspect='auto', vmin=-1, vmax=1)
        ax9.set_xticks(range(len(corr_matrix.columns)))
        ax9.set_yticks(range(len(corr_matrix.columns)))
        ax9.set_xticklabels(corr_matrix.columns, rotation=45)
        ax9.set_yticklabels(corr_matrix.columns)
        
        # Add text annotations
        for i in range(len(corr_matrix)):
            for j in range(len(corr_matrix)):
                text = ax9.text(j, i, f'{corr_matrix.iloc[i, j]:.2f}',
                              ha="center", va="center", color="black", fontsize=8)
        
        ax9.set_title(f'{asset} APR Correlation Matrix', fontweight='bold')
        plt.colorbar(im, ax=ax9)
        
        # 10. STATISTICAL METRICS TABLE
        ax10 = fig.add_subplot(gs[4, 1:])
        
        # Calculate statistics for each contract
        stats_data = []
        for contract, data in basis_results.items():
            stats = {
                'Contract': contract.split('_')[1],
                'Count': len(data),
                'Mean APR': f"{data['apr'].mean():.2f}%",
                'Median APR': f"{data['apr'].median():.2f}%",
                'Std APR': f"{data['apr'].std():.2f}%",
                'Sharpe': f"{(data['apr'].mean()/data['apr'].std()):.2f}",
                'Max APR': f"{data['apr'].max():.1f}%",
                'Min APR': f"{data['apr'].min():.1f}%",
                '>3%': f"{(data['apr'] > 3).mean()*100:.1f}%",
                '>10%': f"{(data['apr'] > 10).mean()*100:.1f}%"
            }
            stats_data.append(list(stats.values()))
        
        # Create table
        col_labels = ['Contract', 'Count', 'Mean', 'Median', 'Std', 
                     'Sharpe', 'Max', 'Min', '>3%', '>10%']
        
        table = ax10.table(cellText=stats_data, colLabels=col_labels,
                          cellLoc='center', loc='center')
        table.auto_set_font_size(False)
        table.set_fontsize(9)
        table.scale(1, 2)
        
        ax10.axis('off')
        ax10.set_title(f'{asset} Contract Statistics Summary', 
                      fontweight='bold', fontsize=12, pad=20)
        
        # 11. OVERALL SUMMARY
        ax11 = fig.add_subplot(gs[5, :])
        ax11.axis('off')
        
        # Calculate overall statistics
        all_data = pd.concat(list(basis_results.values()))
        
        summary_text = f"""
📊 {asset} OVERALL CASH-CARRY STATISTICS

DATA COVERAGE:
• Total Data Points: {len(all_data):,}
• Contracts Analyzed: {len(basis_results)}
• Date Range: {all_data['datetime'].min().strftime('%Y-%m-%d')} to {all_data['datetime'].max().strftime('%Y-%m-%d')}

APR METRICS:
• Average APR: {all_data['apr'].mean():.2f}%
• Median APR: {all_data['apr'].median():.2f}%
• Standard Deviation: {all_data['apr'].std():.2f}%
• Sharpe Ratio: {(all_data['apr'].mean()/all_data['apr'].std()):.2f}
• Skewness: {scipy_stats.skew(all_data['apr']):.2f}
• Kurtosis: {scipy_stats.kurtosis(all_data['apr']):.2f}

PROFITABILITY:
• Positive APR: {(all_data['apr'] > 0).mean()*100:.1f}% | APR > 3%: {(all_data['apr'] > 3).mean()*100:.1f}% | APR > 5%: {(all_data['apr'] > 5).mean()*100:.1f}% | APR > 10%: {(all_data['apr'] > 10).mean()*100:.1f}% | APR > 20%: {(all_data['apr'] > 20).mean()*100:.1f}%

EXTREME VALUES:
• Maximum APR: {all_data['apr'].max():.1f}% | Minimum APR: {all_data['apr'].min():.1f}% | 95th Percentile: {all_data['apr'].quantile(0.95):.1f}% | 5th Percentile: {all_data['apr'].quantile(0.05):.1f}%

BASIS STATISTICS:
• Average Basis: ${all_data['basis'].mean():.2f} | Max Basis: ${all_data['basis'].max():.2f} | Min Basis: ${all_data['basis'].min():.2f} | Positive Basis: {(all_data['basis'] > 0).mean()*100:.1f}%
        """
        
        ax11.text(0.5, 0.5, summary_text, transform=ax11.transAxes,
                 fontsize=11, ha='center', va='center', fontweight='bold',
                 bbox=dict(boxstyle='round,pad=0.5', facecolor='lightblue', alpha=0.9))
        
        # Format all date axes
        for ax in [ax1, ax2, ax3, ax7]:
            if hasattr(ax, 'xaxis'):
                ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
                plt.setp(ax.xaxis.get_majorticklabels(), rotation=45, ha='right')
        
        # Main title
        plt.suptitle(f'{asset} Complete Basis & APR Analysis - Real Data', 
                    fontsize=18, fontweight='bold', y=1.01)
        
        # Save figure
        filename = f"{asset.lower()}_complete_basis_apr_analysis.png"
        filepath = self.output_dir / filename
        plt.savefig(filepath, dpi=300, bbox_inches='tight', facecolor='white')
        plt.close()
        
        print(f"💾 Saved: {filename}")
        
        return filepath
    
    def run_complete_analysis(self):
        """Run complete analysis for both BTC and ETH."""
        
        print("\n" + "="*70)
        print("🚀 RUNNING COMPLETE BASIS & APR ANALYSIS")
        print("="*70)
        
        results = {}
        
        for asset in ['BTC', 'ETH']:
            # Load and align data
            spot_data, futures_data = self.load_and_align_data(asset)
            
            if spot_data is None or futures_data is None:
                print(f"❌ Could not load {asset} data")
                continue
            
            # Calculate basis and APR
            basis_results = self.calculate_basis_apr_with_overlap(spot_data, futures_data, asset)
            
            if len(basis_results) == 0:
                print(f"❌ No basis results for {asset}")
                continue
            
            # Create comprehensive charts
            chart_path = self.create_comprehensive_basis_apr_charts(asset, basis_results)
            
            results[asset] = {
                'basis_results': basis_results,
                'chart_path': chart_path
            }
            
            # Print summary
            all_data = pd.concat(list(basis_results.values()))
            print(f"\n✅ {asset} ANALYSIS COMPLETE")
            print(f"   • Contracts with data: {len(basis_results)}")
            print(f"   • Total data points: {len(all_data):,}")
            print(f"   • Average APR: {all_data['apr'].mean():.2f}%")
            print(f"   • Max APR: {all_data['apr'].max():.1f}%")
            print(f"   • Profitable (>3%): {(all_data['apr'] > 3).mean()*100:.1f}%")
        
        return results

def main():
    """Main execution."""
    
    print("🎯 COMPLETE BASIS & APR ANALYSIS")
    print("📊 Ensuring proper data alignment and comprehensive visualization")
    print("🚫 Using only real Binance data")
    
    analyzer = CompleteBasisAPRAnalyzer()
    results = analyzer.run_complete_analysis()
    
    if results:
        print("\n" + "="*70)
        print("🎉 COMPLETE ANALYSIS FINISHED!")
        print("="*70)
        
        for asset, data in results.items():
            if data:
                all_basis = pd.concat(list(data['basis_results'].values()))
                print(f"\n📊 {asset} Final Results:")
                print(f"   • Contracts analyzed: {len(data['basis_results'])}")
                print(f"   • Total basis calculations: {len(all_basis):,}")
                print(f"   • Average APR: {all_basis['apr'].mean():.2f}%")
                print(f"   • Chart: {data['chart_path'].name}")
        
        print(f"\n📁 All charts saved to: {analyzer.output_dir.absolute()}")
        print("✅ Complete basis and APR analysis ready for trading strategies!")
    else:
        print("\n❌ No analysis completed")

if __name__ == "__main__":
    main()