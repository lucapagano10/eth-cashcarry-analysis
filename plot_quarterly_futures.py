#!/usr/bin/env python3
"""
Plot Real Quarterly Futures Data
================================
Professional visualization of actual BTC and ETH quarterly futures data.
No mocked data - everything from real Binance quarterly contracts.
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from pathlib import Path
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

class QuarterlyFuturesAnalyzer:
    """Analyze and plot real quarterly futures data."""
    
    def __init__(self, data_dir="quarterly_15m_data"):
        self.data_dir = Path(data_dir)
        self.output_dir = Path("quarterly_charts")
        self.output_dir.mkdir(exist_ok=True)
        
        # Real quarterly contracts we downloaded
        self.contracts = {
            'BTC': [
                'BTCUSD_230331', 'BTCUSD_230630', 'BTCUSD_230929', 'BTCUSD_231229',
                'BTCUSD_240329', 'BTCUSD_240628', 'BTCUSD_240927', 'BTCUSD_241227'
            ],
            'ETH': [
                'ETHUSD_230331', 'ETHUSD_230630', 'ETHUSD_230929', 'ETHUSD_231229', 
                'ETHUSD_240329', 'ETHUSD_240628', 'ETHUSD_240927', 'ETHUSD_241227'
            ]
        }
        
        print("🎯 QUARTERLY FUTURES ANALYZER")
        print("📊 Using REAL Binance quarterly contracts data")
        print(f"📁 Data directory: {self.data_dir.absolute()}")
        print(f"📈 Output directory: {self.output_dir.absolute()}")
        
    def load_contract_data(self, contract_symbol, sample_rate=4):
        """Load real data from a quarterly contract."""
        
        print(f"📊 Loading {contract_symbol}...")
        
        # Find the contract directory
        contract_dir = self.data_dir / f"{contract_symbol}_15m"
        data_path = contract_dir / "data" / "futures" / "cm" / "daily" / "klines" / contract_symbol / "15m"
        
        if not data_path.exists():
            print(f"❌ Data path not found: {data_path}")
            return None
            
        # Find all CSV files
        csv_files = list(data_path.glob("*.csv"))
        print(f"   📁 Found {len(csv_files)} files")
        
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
            print(f"   ❌ No valid data loaded")
            return None
            
        # Combine all data
        combined_df = pd.concat(dfs, ignore_index=True)
        
        # Process timestamps and clean data
        combined_df['datetime'] = pd.to_datetime(combined_df['open_time'], unit='ms')
        combined_df = combined_df.sort_values('datetime')
        combined_df = combined_df.drop_duplicates(subset=['datetime'])
        
        # Convert price columns to numeric
        price_cols = ['open', 'high', 'low', 'close', 'volume']
        for col in price_cols:
            combined_df[col] = pd.to_numeric(combined_df[col], errors='coerce')
        
        # Sample data for plotting efficiency (every 4th point = hourly from 15min)
        if len(combined_df) > 5000:
            combined_df = combined_df.iloc[::sample_rate].copy()
            print(f"   📉 Sampled to {len(combined_df):,} points (hourly intervals)")
        
        # Add contract metadata
        combined_df['contract'] = contract_symbol
        combined_df['expiry'] = self._parse_expiry_date(contract_symbol)
        
        print(f"   ✅ Loaded {len(combined_df):,} records")
        print(f"   📅 Range: {combined_df['datetime'].min()} to {combined_df['datetime'].max()}")
        print(f"   💰 Price: ${combined_df['close'].min():.2f} - ${combined_df['close'].max():.2f}")
        
        return combined_df
        
    def _parse_expiry_date(self, contract_symbol):
        """Parse expiry date from contract symbol."""
        try:
            date_part = contract_symbol.split('_')[1]  # e.g., '230331'
            year = 2000 + int(date_part[:2])  # 23 -> 2023
            month = int(date_part[2:4])       # 03 -> 3
            day = int(date_part[4:6])         # 31 -> 31
            return datetime(year, month, day)
        except:
            return None
            
    def plot_asset_quarterly_futures(self, asset='BTC'):
        """Plot all quarterly futures for an asset."""
        
        print(f"\n📈 PLOTTING {asset} QUARTERLY FUTURES")
        print("=" * 50)
        
        # Load all contracts for this asset
        contract_data = {}
        colors = plt.cm.tab10(np.linspace(0, 1, len(self.contracts[asset])))
        
        for contract in self.contracts[asset]:
            data = self.load_contract_data(contract)
            if data is not None:
                contract_data[contract] = data
        
        if len(contract_data) == 0:
            print(f"❌ No data loaded for {asset}")
            return None
            
        print(f"\n✅ Loaded {len(contract_data)} contracts for {asset}")
        
        # Create comprehensive figure
        fig = plt.figure(figsize=(20, 16))
        gs = fig.add_gridspec(4, 2, height_ratios=[3, 1.5, 1.5, 1], hspace=0.4, wspace=0.3)
        
        # 1. Price Evolution - All Contracts
        ax1 = fig.add_subplot(gs[0, :])
        
        for i, (contract, data) in enumerate(contract_data.items()):
            expiry_date = data['expiry'].iloc[0]
            expiry_str = expiry_date.strftime('%b %Y')
            
            ax1.plot(data['datetime'], data['close'], 
                    color=colors[i], linewidth=1.5, alpha=0.8,
                    label=f'{contract} (Exp: {expiry_str})')
        
        ax1.set_title(f'{asset} Quarterly Futures - Price Evolution (Real Data)', 
                     fontsize=16, fontweight='bold')
        ax1.set_ylabel('Price (USD)', fontweight='bold', fontsize=12)
        ax1.legend(bbox_to_anchor=(1.05, 1), loc='upper left', fontsize=10)
        ax1.grid(True, alpha=0.3)
        
        # 2. Volume Analysis
        ax2 = fig.add_subplot(gs[1, 0])
        
        # Aggregate volume by quarter
        quarterly_volume = {}
        for contract, data in contract_data.items():
            expiry = data['expiry'].iloc[0]
            quarter = f"{expiry.year}Q{(expiry.month-1)//3 + 1}"
            total_vol = data['volume'].sum()
            quarterly_volume[quarter] = quarterly_volume.get(quarter, 0) + total_vol
        
        quarters = list(quarterly_volume.keys())
        volumes = list(quarterly_volume.values())
        
        ax2.bar(quarters, volumes, color=colors[0], alpha=0.7)
        ax2.set_title(f'{asset} Quarterly Volume', fontweight='bold', fontsize=12)
        ax2.set_ylabel('Total Volume', fontweight='bold')
        ax2.tick_params(axis='x', rotation=45)
        ax2.grid(True, alpha=0.3)
        
        # 3. Contract Lifespan Analysis
        ax3 = fig.add_subplot(gs[1, 1])
        
        lifespans = []
        contract_names = []
        for contract, data in contract_data.items():
            start_date = data['datetime'].min()
            end_date = data['datetime'].max()
            lifespan_days = (end_date - start_date).days
            lifespans.append(lifespan_days)
            contract_names.append(contract.split('_')[1])  # Just the date part
        
        ax3.bar(contract_names, lifespans, color=colors[1], alpha=0.7)
        ax3.set_title(f'{asset} Contract Lifespans', fontweight='bold', fontsize=12)
        ax3.set_ylabel('Days of Trading', fontweight='bold')
        ax3.tick_params(axis='x', rotation=45)
        ax3.grid(True, alpha=0.3)
        
        # 4. Price Distribution by Contract
        ax4 = fig.add_subplot(gs[2, :])
        
        all_prices = []
        contract_labels = []
        
        for contract, data in contract_data.items():
            prices = data['close'].values
            all_prices.extend(prices)
            contract_labels.extend([contract.split('_')[1]] * len(prices))
        
        # Create box plot
        price_data = []
        labels = []
        for contract, data in contract_data.items():
            price_data.append(data['close'].values)
            labels.append(contract.split('_')[1])
        
        bp = ax4.boxplot(price_data, labels=labels, patch_artist=True)
        for patch, color in zip(bp['boxes'], colors):
            patch.set_facecolor(color)
            patch.set_alpha(0.7)
        
        ax4.set_title(f'{asset} Price Distribution by Contract', fontweight='bold', fontsize=12)
        ax4.set_ylabel('Price (USD)', fontweight='bold')
        ax4.tick_params(axis='x', rotation=45)
        ax4.grid(True, alpha=0.3)
        
        # 5. Summary Statistics Table
        ax5 = fig.add_subplot(gs[3, :])
        ax5.axis('off')
        
        # Calculate summary stats
        summary_data = []
        for contract, data in contract_data.items():
            expiry = data['expiry'].iloc[0]
            stats = {
                'Contract': contract.split('_')[1],
                'Expiry': expiry.strftime('%Y-%m-%d'),
                'Records': f"{len(data):,}",
                'Price Range': f"${data['close'].min():.0f} - ${data['close'].max():.0f}",
                'Avg Volume': f"{data['volume'].mean():,.0f}",
                'Total Volume': f"{data['volume'].sum():,.0f}"
            }
            summary_data.append(list(stats.values()))
        
        # Create table
        headers = ['Contract', 'Expiry', 'Records', 'Price Range', 'Avg Volume', 'Total Volume']
        table = ax5.table(cellText=summary_data, colLabels=headers,
                         cellLoc='center', loc='center', colWidths=[0.12, 0.15, 0.12, 0.18, 0.15, 0.15])
        table.auto_set_font_size(False)
        table.set_fontsize(9)
        table.scale(1, 2.5)
        ax5.set_title(f'{asset} Quarterly Futures Summary Statistics', 
                     fontweight='bold', fontsize=14, pad=20)
        
        # Format dates for time series
        for ax in [ax1]:
            ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
            ax.xaxis.set_major_locator(mdates.MonthLocator(interval=3))
            plt.setp(ax.xaxis.get_majorticklabels(), rotation=45, ha='right')
        
        # Save chart
        filename = f"{asset.lower()}_quarterly_futures_analysis.png"
        filepath = self.output_dir / filename
        plt.savefig(filepath, dpi=300, bbox_inches='tight', facecolor='white')
        plt.close()
        
        print(f"💾 Saved: {filename}")
        return filepath
        
    def create_term_structure_analysis(self):
        """Create term structure analysis across all contracts."""
        
        print(f"\n📊 CREATING TERM STRUCTURE ANALYSIS")
        print("=" * 50)
        
        # This will analyze the yield curve and spreads between contracts
        # For now, let's create the individual asset charts
        
        results = {}
        
        for asset in ['BTC', 'ETH']:
            try:
                chart_path = self.plot_asset_quarterly_futures(asset)
                if chart_path:
                    results[asset] = chart_path
                    print(f"✅ {asset} quarterly analysis completed")
            except Exception as e:
                print(f"❌ Error analyzing {asset}: {e}")
                continue
        
        return results

def main():
    """Main execution function."""
    
    print("🎯 QUARTERLY FUTURES VISUALIZATION")
    print("📊 Creating professional charts from REAL quarterly data")
    print("🚫 No mocked data - everything from actual Binance contracts")
    print("=" * 60)
    
    analyzer = QuarterlyFuturesAnalyzer()
    results = analyzer.create_term_structure_analysis()
    
    if results:
        print(f"\n🎉 SUCCESS: Generated quarterly futures charts")
        print(f"📈 Charts created for: {list(results.keys())}")
        print(f"📁 Charts saved to: {analyzer.output_dir.absolute()}")
        
        for asset, chart_path in results.items():
            print(f"   📊 {asset}: {chart_path.name}")
            
        print(f"\n🎯 ANALYSIS COMPLETE")
        print(f"✅ Real quarterly futures data visualized")
        print(f"📈 Ready for advanced term structure strategies")
        
    else:
        print(f"\n❌ No charts generated")

if __name__ == "__main__":
    main()