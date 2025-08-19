#!/usr/bin/env python3
"""
Spot vs Quarterly Futures Basis Analysis
========================================
Professional cash-carry analysis with APR calculations and statistical metrics.
Real data only - no mocked data.
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from pathlib import Path
from datetime import datetime, timedelta
import warnings
import seaborn as sns
from scipy import stats
warnings.filterwarnings('ignore')

class SpotFuturesBasisAnalyzer:
    """Comprehensive spot vs futures basis analysis."""
    
    def __init__(self, quarterly_data_dir="quarterly_15m_data", spot_data_dir="spot_15m_data"):
        self.quarterly_dir = Path(quarterly_data_dir)
        self.spot_dir = Path(spot_data_dir)
        self.output_dir = Path("basis_analysis_charts")
        self.output_dir.mkdir(exist_ok=True)
        
        print("🎯 SPOT VS FUTURES BASIS ANALYZER")
        print("📊 Real cash-carry analysis with statistical metrics")
        print(f"📁 Quarterly data: {self.quarterly_dir.absolute()}")
        print(f"📁 Spot data: {self.spot_dir.absolute()}")
        print(f"📈 Output: {self.output_dir.absolute()}")
        
    def load_spot_data(self, symbol, sample_rate=4):
        """Load spot data for basis calculation."""
        
        print(f"📊 Loading spot {symbol}...")
        
        if symbol == 'BTC':
            spot_symbol = 'BTCUSDT'
        elif symbol == 'ETH':
            spot_symbol = 'ETHUSDT'
        else:
            return None
            
        spot_dir = self.spot_dir / f"{spot_symbol}_15m"
        data_path = spot_dir / "data" / "spot" / "daily" / "klines" / spot_symbol / "15m"
        
        if not data_path.exists():
            print(f"   ❌ Spot data path not found: {data_path}")
            return None
            
        # Find CSV files
        csv_files = list(data_path.glob("*.csv"))
        print(f"   📁 Found {len(csv_files)} spot files")
        
        if len(csv_files) == 0:
            print(f"   ❌ No CSV files found")
            return None
            
        # Load and combine data
        dfs = []
        for file in sorted(csv_files):
            try:
                df = pd.read_csv(file)
                dfs.append(df)
            except Exception as e:
                print(f"   ⚠️  Error reading {file.name}: {e}")
                continue
                
        if len(dfs) == 0:
            return None
            
        # Combine and process
        combined_df = pd.concat(dfs, ignore_index=True)
        combined_df['datetime'] = pd.to_datetime(combined_df['open_time'], unit='ms')
        combined_df = combined_df.sort_values('datetime')
        combined_df = combined_df.drop_duplicates(subset=['datetime'])
        
        # Convert to numeric
        price_cols = ['open', 'high', 'low', 'close', 'volume']
        for col in price_cols:
            combined_df[col] = pd.to_numeric(combined_df[col], errors='coerce')
        
        # Sample for efficiency
        if len(combined_df) > 10000:
            combined_df = combined_df.iloc[::sample_rate].copy()
            print(f"   📉 Sampled to {len(combined_df):,} points")
        
        combined_df['symbol'] = symbol
        
        print(f"   ✅ Loaded {len(combined_df):,} spot records")
        print(f"   📅 Range: {combined_df['datetime'].min()} to {combined_df['datetime'].max()}")
        print(f"   💰 Price: ${combined_df['close'].min():.2f} - ${combined_df['close'].max():.2f}")
        
        return combined_df
        
    def load_quarterly_data(self, contract_symbol, sample_rate=4):
        """Load quarterly futures data."""
        
        print(f"📊 Loading {contract_symbol}...")
        
        contract_dir = self.quarterly_dir / f"{contract_symbol}_15m"
        data_path = contract_dir / "data" / "futures" / "cm" / "daily" / "klines" / contract_symbol / "15m"
        
        if not data_path.exists():
            print(f"   ❌ Contract data not found: {data_path}")
            return None
            
        csv_files = list(data_path.glob("*.csv"))
        print(f"   📁 Found {len(csv_files)} files")
        
        if len(csv_files) == 0:
            return None
            
        # Load data
        dfs = []
        for file in sorted(csv_files):
            try:
                df = pd.read_csv(file)
                dfs.append(df)
            except Exception as e:
                continue
                
        if len(dfs) == 0:
            return None
            
        combined_df = pd.concat(dfs, ignore_index=True)
        combined_df['datetime'] = pd.to_datetime(combined_df['open_time'], unit='ms')
        combined_df = combined_df.sort_values('datetime')
        combined_df = combined_df.drop_duplicates(subset=['datetime'])
        
        # Convert to numeric
        price_cols = ['open', 'high', 'low', 'close', 'volume']
        for col in price_cols:
            combined_df[col] = pd.to_numeric(combined_df[col], errors='coerce')
        
        # Sample for efficiency
        if len(combined_df) > 10000:
            combined_df = combined_df.iloc[::sample_rate].copy()
        
        # Add contract metadata
        combined_df['contract'] = contract_symbol
        combined_df['expiry'] = self._parse_expiry_date(contract_symbol)
        
        print(f"   ✅ Loaded {len(combined_df):,} futures records")
        
        return combined_df
        
    def _parse_expiry_date(self, contract_symbol):
        """Parse expiry date from contract symbol."""
        try:
            date_part = contract_symbol.split('_')[1]
            year = 2000 + int(date_part[:2])
            month = int(date_part[2:4])
            day = int(date_part[4:6])
            return datetime(year, month, day)
        except:
            return None
            
    def calculate_basis_metrics(self, spot_data, futures_data):
        """Calculate comprehensive basis metrics."""
        
        print("   🧮 Calculating basis metrics...")
        
        # Merge spot and futures data on datetime
        merged = pd.merge(spot_data[['datetime', 'close']], 
                         futures_data[['datetime', 'close', 'expiry']],
                         on='datetime', suffixes=('_spot', '_futures'))
        
        if len(merged) == 0:
            print("   ❌ No overlapping data for basis calculation")
            return None
            
        # Calculate basic metrics
        merged['basis'] = merged['close_futures'] - merged['close_spot']
        merged['basis_pct'] = (merged['basis'] / merged['close_spot']) * 100
        
        # Calculate time to expiry
        merged['days_to_expiry'] = (merged['expiry'] - merged['datetime']).dt.days
        merged['years_to_expiry'] = merged['days_to_expiry'] / 365.25
        
        # Calculate annualized APR from basis
        # APR = (Futures/Spot - 1) / Time_to_Expiry * 365
        merged['price_ratio'] = merged['close_futures'] / merged['close_spot']
        merged['apr'] = ((merged['price_ratio'] - 1) / merged['years_to_expiry']) * 100
        
        # Filter out invalid data (negative time to expiry, extreme APRs)
        merged = merged[
            (merged['days_to_expiry'] > 0) & 
            (merged['days_to_expiry'] < 400) & 
            (merged['apr'].abs() < 500)  # Filter extreme APRs
        ].copy()
        
        if len(merged) == 0:
            print("   ❌ No valid basis data after filtering")
            return None
        
        print(f"   ✅ Calculated basis for {len(merged):,} data points")
        print(f"   📊 Basis range: {merged['basis'].min():.2f} to {merged['basis'].max():.2f}")
        print(f"   📈 APR range: {merged['apr'].min():.2f}% to {merged['apr'].max():.2f}%")
        
        return merged
        
    def create_comprehensive_basis_analysis(self, asset='BTC'):
        """Create comprehensive basis analysis for an asset."""
        
        print(f"\n🎯 COMPREHENSIVE BASIS ANALYSIS - {asset}")
        print("=" * 60)
        
        # Load spot data
        spot_data = self.load_spot_data(asset)
        if spot_data is None:
            print(f"❌ Could not load {asset} spot data")
            return None
            
        # Define quarterly contracts for the asset
        if asset == 'BTC':
            contracts = [
                'BTCUSD_230929', 'BTCUSD_231229', 'BTCUSD_240329', 
                'BTCUSD_240628', 'BTCUSD_240927', 'BTCUSD_241227'
            ]
        elif asset == 'ETH':
            contracts = [
                'ETHUSD_230929', 'ETHUSD_231229', 'ETHUSD_240329',
                'ETHUSD_240628', 'ETHUSD_240927', 'ETHUSD_241227'
            ]
        else:
            return None
            
        # Calculate basis for each contract
        all_basis_data = []
        contract_stats = {}
        
        for contract in contracts:
            futures_data = self.load_quarterly_data(contract)
            if futures_data is None:
                continue
                
            basis_data = self.calculate_basis_metrics(spot_data, futures_data)
            if basis_data is None:
                continue
                
            basis_data['contract'] = contract
            all_basis_data.append(basis_data)
            
            # Calculate statistics for this contract
            stats_dict = {
                'contract': contract,
                'expiry': basis_data['expiry'].iloc[0],
                'data_points': len(basis_data),
                'avg_basis': basis_data['basis'].mean(),
                'std_basis': basis_data['basis'].std(),
                'avg_apr': basis_data['apr'].mean(),
                'std_apr': basis_data['apr'].std(),
                'median_apr': basis_data['apr'].median(),
                'min_apr': basis_data['apr'].min(),
                'max_apr': basis_data['apr'].max(),
                'positive_basis_pct': (basis_data['basis'] > 0).mean() * 100,
                'avg_days_to_expiry': basis_data['days_to_expiry'].mean()
            }
            contract_stats[contract] = stats_dict
            
        if len(all_basis_data) == 0:
            print(f"❌ No basis data calculated for {asset}")
            return None
            
        # Combine all basis data
        combined_basis = pd.concat(all_basis_data, ignore_index=True)
        
        print(f"\n✅ Basis analysis complete for {asset}")
        print(f"📊 Analyzed {len(contract_stats)} contracts")
        print(f"📈 Total data points: {len(combined_basis):,}")
        
        # Create visualizations
        self.plot_comprehensive_basis_analysis(asset, combined_basis, contract_stats)
        
        return combined_basis, contract_stats
        
    def plot_comprehensive_basis_analysis(self, asset, basis_data, contract_stats):
        """Create comprehensive basis analysis charts."""
        
        print(f"\n📊 Creating {asset} basis analysis charts...")
        
        # Create figure with multiple subplots
        fig = plt.figure(figsize=(24, 18))
        gs = fig.add_gridspec(5, 3, height_ratios=[2, 1.5, 1.5, 1, 1.5], hspace=0.4, wspace=0.3)
        
        colors = plt.cm.viridis(np.linspace(0, 1, len(contract_stats)))
        
        # 1. Main Time Series: Basis Evolution
        ax1 = fig.add_subplot(gs[0, :])
        
        for i, (contract, stats) in enumerate(contract_stats.items()):
            contract_data = basis_data[basis_data['contract'] == contract]
            if len(contract_data) > 0:
                expiry_str = stats['expiry'].strftime('%b %Y')
                ax1.plot(contract_data['datetime'], contract_data['basis'], 
                        color=colors[i], linewidth=1.5, alpha=0.8,
                        label=f'{contract.split("_")[1]} (Exp: {expiry_str})')
        
        ax1.axhline(y=0, color='red', linestyle='--', alpha=0.5, linewidth=1)
        ax1.set_title(f'{asset} Quarterly Futures Basis Evolution (Futures - Spot)', 
                     fontsize=16, fontweight='bold')
        ax1.set_ylabel('Basis (USD)', fontweight='bold', fontsize=12)
        ax1.legend(bbox_to_anchor=(1.05, 1), loc='upper left', fontsize=10)
        ax1.grid(True, alpha=0.3)
        
        # 2. APR Time Series
        ax2 = fig.add_subplot(gs[1, :])
        
        for i, (contract, stats) in enumerate(contract_stats.items()):
            contract_data = basis_data[basis_data['contract'] == contract]
            if len(contract_data) > 0:
                ax2.plot(contract_data['datetime'], contract_data['apr'], 
                        color=colors[i], linewidth=1.5, alpha=0.8)
        
        ax2.axhline(y=0, color='red', linestyle='--', alpha=0.5, linewidth=1)
        ax2.set_title(f'{asset} Annualized APR from Basis', fontsize=14, fontweight='bold')
        ax2.set_ylabel('APR (%)', fontweight='bold')
        ax2.grid(True, alpha=0.3)
        
        # 3. APR Distribution by Contract
        ax3 = fig.add_subplot(gs[2, 0])
        
        apr_data = []
        contract_labels = []
        for contract, stats in contract_stats.items():
            contract_data = basis_data[basis_data['contract'] == contract]
            if len(contract_data) > 0:
                apr_data.append(contract_data['apr'].values)
                contract_labels.append(contract.split('_')[1])
        
        if apr_data:
            bp = ax3.boxplot(apr_data, labels=contract_labels, patch_artist=True)
            for patch, color in zip(bp['boxes'], colors):
                patch.set_facecolor(color)
                patch.set_alpha(0.7)
        
        ax3.set_title(f'{asset} APR Distribution', fontweight='bold', fontsize=12)
        ax3.set_ylabel('APR (%)', fontweight='bold')
        ax3.tick_params(axis='x', rotation=45)
        ax3.grid(True, alpha=0.3)
        
        # 4. Basis vs Days to Expiry Scatter
        ax4 = fig.add_subplot(gs[2, 1])
        
        for i, (contract, stats) in enumerate(contract_stats.items()):
            contract_data = basis_data[basis_data['contract'] == contract]
            if len(contract_data) > 0:
                ax4.scatter(contract_data['days_to_expiry'], contract_data['apr'], 
                           color=colors[i], alpha=0.6, s=10)
        
        ax4.set_title(f'{asset} APR vs Time to Expiry', fontweight='bold', fontsize=12)
        ax4.set_xlabel('Days to Expiry', fontweight='bold')
        ax4.set_ylabel('APR (%)', fontweight='bold')
        ax4.grid(True, alpha=0.3)
        
        # 5. Contango/Backwardation Analysis
        ax5 = fig.add_subplot(gs[2, 2])
        
        contango_pcts = []
        contract_names = []
        for contract, stats in contract_stats.items():
            contango_pcts.append(stats['positive_basis_pct'])
            contract_names.append(contract.split('_')[1])
        
        bars = ax5.bar(contract_names, contango_pcts, color=colors, alpha=0.7)
        ax5.axhline(y=50, color='red', linestyle='--', alpha=0.5, linewidth=1)
        ax5.set_title(f'{asset} Contango % by Contract', fontweight='bold', fontsize=12)
        ax5.set_ylabel('% Time in Contango', fontweight='bold')
        ax5.tick_params(axis='x', rotation=45)
        ax5.grid(True, alpha=0.3)
        
        # 6. Statistical Summary Table
        ax6 = fig.add_subplot(gs[3, :])
        ax6.axis('off')
        
        # Prepare summary statistics
        summary_data = []
        for contract, stats in contract_stats.items():
            row = [
                contract.split('_')[1],
                stats['expiry'].strftime('%Y-%m-%d'),
                f"{stats['data_points']:,}",
                f"{stats['avg_apr']:.2f}%",
                f"{stats['std_apr']:.2f}%",
                f"{stats['median_apr']:.2f}%",
                f"{stats['min_apr']:.1f}% / {stats['max_apr']:.1f}%",
                f"{stats['positive_basis_pct']:.1f}%"
            ]
            summary_data.append(row)
        
        headers = ['Contract', 'Expiry', 'Data Points', 'Avg APR', 'Std APR', 
                  'Median APR', 'Min/Max APR', 'Contango %']
        table = ax6.table(cellText=summary_data, colLabels=headers,
                         cellLoc='center', loc='center', 
                         colWidths=[0.12, 0.15, 0.12, 0.12, 0.12, 0.12, 0.15, 0.12])
        table.auto_set_font_size(False)
        table.set_fontsize(9)
        table.scale(1, 2.5)
        ax6.set_title(f'{asset} Quarterly Futures Basis Statistics', 
                     fontweight='bold', fontsize=14, pad=20)
        
        # 7. Overall Portfolio Statistics
        ax7 = fig.add_subplot(gs[4, :])
        ax7.axis('off')
        
        # Calculate overall portfolio statistics
        overall_stats = {
            'Total Data Points': f"{len(basis_data):,}",
            'Average APR': f"{basis_data['apr'].mean():.2f}%",
            'Median APR': f"{basis_data['apr'].median():.2f}%",
            'APR Standard Deviation': f"{basis_data['apr'].std():.2f}%",
            'Sharpe Ratio (APR/Std)': f"{(basis_data['apr'].mean() / basis_data['apr'].std()):.2f}",
            'Positive APR %': f"{(basis_data['apr'] > 0).mean() * 100:.1f}%",
            'APR > 5% occasions': f"{(basis_data['apr'] > 5).mean() * 100:.1f}%",
            'APR > 10% occasions': f"{(basis_data['apr'] > 10).mean() * 100:.1f}%",
            'Max Drawdown (APR)': f"{(basis_data['apr'].max() - basis_data['apr'].min()):.2f}%",
            'Profitable Opportunities (APR>3%)': f"{(basis_data['apr'] > 3).mean() * 100:.1f}%"
        }
        
        # Create two-column layout for overall stats
        stats_text = ""
        stats_items = list(overall_stats.items())
        mid_point = len(stats_items) // 2
        
        for i in range(max(mid_point, len(stats_items) - mid_point)):
            left_item = stats_items[i] if i < len(stats_items) else ("", "")
            right_idx = i + mid_point
            right_item = stats_items[right_idx] if right_idx < len(stats_items) else ("", "")
            
            stats_text += f"{left_item[0]:<25}: {left_item[1]:<15}    {right_item[0]:<25}: {right_item[1]}\n"
        
        ax7.text(0.5, 0.5, f"📊 OVERALL {asset} CASH-CARRY STATISTICS\n\n{stats_text}",
                ha='center', va='center', fontsize=11, fontweight='bold',
                transform=ax7.transAxes,
                bbox=dict(boxstyle='round,pad=1', facecolor='lightblue', alpha=0.8))
        
        # Format time series axes
        for ax in [ax1, ax2]:
            ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
            ax.xaxis.set_major_locator(mdates.MonthLocator(interval=3))
            plt.setp(ax.xaxis.get_majorticklabels(), rotation=45, ha='right')
        
        # Save chart
        filename = f"{asset.lower()}_spot_futures_basis_analysis.png"
        filepath = self.output_dir / filename
        plt.savefig(filepath, dpi=300, bbox_inches='tight', facecolor='white')
        plt.close()
        
        print(f"💾 Saved: {filename}")
        return filepath

def main():
    """Main execution function."""
    
    print("🎯 SPOT VS FUTURES BASIS ANALYSIS")
    print("📊 Professional cash-carry analysis with real data")
    print("🚫 No mocked data - everything from actual Binance data")
    print("=" * 70)
    
    analyzer = SpotFuturesBasisAnalyzer()
    
    results = {}
    
    # Analyze BTC and ETH
    for asset in ['BTC', 'ETH']:
        try:
            basis_data, contract_stats = analyzer.create_comprehensive_basis_analysis(asset)
            if basis_data is not None:
                results[asset] = {
                    'basis_data': basis_data,
                    'contract_stats': contract_stats,
                    'summary': {
                        'total_points': len(basis_data),
                        'avg_apr': basis_data['apr'].mean(),
                        'profitable_pct': (basis_data['apr'] > 3).mean() * 100
                    }
                }
                print(f"✅ {asset} basis analysis completed")
        except Exception as e:
            print(f"❌ Error analyzing {asset}: {e}")
            continue
    
    if results:
        print(f"\n🎉 SUCCESS: Generated comprehensive basis analysis")
        print(f"📈 Assets analyzed: {list(results.keys())}")
        print(f"📁 Charts saved to: {analyzer.output_dir.absolute()}")
        
        for asset, data in results.items():
            summary = data['summary']
            print(f"\n📊 {asset} Summary:")
            print(f"   • Data points: {summary['total_points']:,}")
            print(f"   • Average APR: {summary['avg_apr']:.2f}%")
            print(f"   • Profitable opportunities: {summary['profitable_pct']:.1f}%")
        
        print(f"\n🎯 ANALYSIS COMPLETE")
        print(f"✅ Real spot vs futures basis analysis")
        print(f"📈 Ready for systematic cash-carry strategies")
        
    else:
        print(f"\n❌ No basis analysis generated")

if __name__ == "__main__":
    main()