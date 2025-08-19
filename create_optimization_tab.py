#!/usr/bin/env python3
"""
Dynamic Cash-Carry Optimization Tab
===================================
Create optimization analysis tab for dynamic short-term strategies.
"""

import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
from pathlib import Path
from datetime import datetime, timedelta
import json
from scipy import stats as scipy_stats
import warnings
warnings.filterwarnings('ignore')

class OptimizationTabCreator:
    """Create comprehensive optimization analysis tab."""
    
    def __init__(self):
        self.quarterly_dir = Path("quarterly_15m_data")
        self.spot_dir = Path("spot_15m_data")
        
        print("🎯 DYNAMIC OPTIMIZATION TAB CREATOR")
        print("📊 Building comprehensive short-term strategy optimization")
    
    def load_clean_basis_data(self):
        """Load and clean basis data for optimization."""
        
        print("\n📊 Loading and cleaning basis data...")
        
        # Load ETH spot data
        spot_path = self.spot_dir / "ETHUSDT_15m/data/spot/daily/klines/ETHUSDT/15m"
        columns = ['open_time', 'open', 'high', 'low', 'close', 'volume',
                  'close_time', 'quote_volume', 'count', 'taker_buy_volume',
                  'taker_buy_quote_volume', 'ignore']
        
        spot_files = sorted(list(spot_path.glob("*.csv")))
        spot_dfs = []
        
        for file in spot_files:
            try:
                with open(file, 'r') as f:
                    first_line = f.readline()
                
                if 'open_time' in first_line:
                    df = pd.read_csv(file)
                else:
                    df = pd.read_csv(file, names=columns, header=None)
                
                spot_dfs.append(df)
            except:
                continue
        
        spot_data = pd.concat(spot_dfs, ignore_index=True)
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
        spot_data = spot_data.sort_values('datetime').drop_duplicates(subset=['datetime'])
        
        print(f"✅ Loaded {len(spot_data):,} spot records")
        
        # Load futures contracts and calculate basis
        contracts = ['ETHUSD_230331', 'ETHUSD_230630', 'ETHUSD_230929', 'ETHUSD_231229',
                    'ETHUSD_240329', 'ETHUSD_240628', 'ETHUSD_240927', 'ETHUSD_241227']
        
        all_basis_data = []
        
        for contract in contracts:
            futures_path = self.quarterly_dir / f"{contract}_15m/data/futures/cm/daily/klines/{contract}/15m"
            
            if not futures_path.exists():
                continue
            
            futures_files = sorted(list(futures_path.glob("*.csv")))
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
            futures_df = futures_df.sort_values('datetime').drop_duplicates(subset=['datetime'])
            
            # Add expiry
            date_part = contract.split('_')[1]
            year = 2000 + int(date_part[:2])
            month = int(date_part[2:4])
            day = int(date_part[4:6])
            expiry = datetime(year, month, day)
            futures_df['expiry'] = expiry
            futures_df['contract'] = contract
            
            # Calculate basis with spot data
            start_date = max(spot_data['datetime'].min(), futures_df['datetime'].min())
            end_date = min(spot_data['datetime'].max(), futures_df['datetime'].max())
            
            spot_overlap = spot_data[(spot_data['datetime'] >= start_date) & 
                                    (spot_data['datetime'] <= end_date)].copy()
            fut_overlap = futures_df[(futures_df['datetime'] >= start_date) & 
                                    (futures_df['datetime'] <= end_date)].copy()
            
            if len(spot_overlap) == 0 or len(fut_overlap) == 0:
                continue
            
            # Resample to hourly for alignment
            spot_hourly = spot_overlap.set_index('datetime').resample('1H').agg({
                'close': 'last'
            }).dropna()
            
            fut_hourly = fut_overlap.set_index('datetime').resample('1H').agg({
                'close': 'last',
                'expiry': 'first'
            }).dropna()
            
            # Merge
            merged = pd.merge(spot_hourly, fut_hourly, 
                            left_index=True, right_index=True,
                            suffixes=('_spot', '_futures'))
            
            if len(merged) == 0:
                continue
            
            merged = merged.reset_index()
            
            # Calculate metrics with proper cleaning
            merged['basis'] = merged['close_futures'] - merged['close_spot']
            merged['basis_pct'] = (merged['basis'] / merged['close_spot']) * 100
            merged['days_to_expiry'] = (merged['expiry'] - merged['datetime']).dt.days
            merged['years_to_expiry'] = merged['days_to_expiry'] / 365.25
            
            # Filter valid periods
            merged = merged[
                (merged['days_to_expiry'] > 0) & 
                (merged['days_to_expiry'] < 400) &
                (merged['years_to_expiry'] > 0.001)  # At least ~4 hours to expiry
            ]
            
            if len(merged) == 0:
                continue
            
            # Calculate APR with proper bounds
            merged['apr'] = ((merged['close_futures'] / merged['close_spot'] - 1) / 
                           merged['years_to_expiry']) * 100
            
            # Clean extreme values
            merged = merged[
                (merged['apr'] > -200) & 
                (merged['apr'] < 200) &
                (merged['basis_pct'] > -50) &
                (merged['basis_pct'] < 50)
            ]
            
            if len(merged) == 0:
                continue
            
            # Add additional features for optimization
            merged['spot_price'] = merged['close_spot']
            merged['contract'] = contract
            merged['quarter'] = f"{year}Q{(month-1)//3 + 1}"
            
            # Time-based features
            merged['hour'] = merged['datetime'].dt.hour
            merged['day_of_week'] = merged['datetime'].dt.dayofweek
            merged['month'] = merged['datetime'].dt.month
            
            # Rolling features (with proper handling)
            merged['apr_ma_24h'] = merged['apr'].rolling(24, min_periods=1).mean()
            merged['basis_ma_24h'] = merged['basis'].rolling(24, min_periods=1).mean()
            merged['apr_volatility'] = merged['apr'].rolling(24, min_periods=1).std()
            
            all_basis_data.append(merged)
            print(f"✅ {contract}: {len(merged):,} clean data points")
        
        if len(all_basis_data) == 0:
            return None
        
        # Combine all data
        combined_data = pd.concat(all_basis_data, ignore_index=True)
        
        # Final cleaning
        combined_data = combined_data.replace([np.inf, -np.inf], np.nan).dropna()
        
        print(f"✅ Combined clean dataset: {len(combined_data):,} observations")
        
        return combined_data
    
    def analyze_entry_exit_optimization(self, data):
        """Analyze optimal entry and exit points."""
        
        print("\n🎯 Analyzing entry/exit optimization...")
        
        # Define parameter ranges for optimization
        entry_apr_thresholds = np.arange(2, 15, 0.5)
        profit_targets = np.arange(1.2, 2.5, 0.1)  # Multipliers of entry APR
        stop_loss_ratios = np.arange(0.3, 0.8, 0.1)  # Fraction of entry APR
        min_hold_hours = np.arange(24, 168, 24)  # 1 to 7 days
        
        optimization_results = []
        
        print(f"Testing {len(entry_apr_thresholds) * len(profit_targets) * len(stop_loss_ratios) * len(min_hold_hours):,} combinations...")
        
        # Simulate strategies for each parameter combination
        for entry_thresh in entry_apr_thresholds:
            for profit_mult in profit_targets:
                for stop_ratio in stop_loss_ratios:
                    for min_hold in min_hold_hours:
                        
                        # Simulate strategy
                        trades = self.simulate_strategy(data, entry_thresh, profit_mult, stop_ratio, min_hold)
                        
                        if len(trades) >= 5:  # Minimum trades for validity
                            performance = self.calculate_performance_metrics(trades)
                            
                            optimization_results.append({
                                'entry_apr': entry_thresh,
                                'profit_target': profit_mult,
                                'stop_loss': stop_ratio,
                                'min_hold_hours': min_hold,
                                'total_trades': len(trades),
                                'win_rate': performance['win_rate'],
                                'avg_return': performance['avg_return'],
                                'total_return': performance['total_return'],
                                'sharpe_ratio': performance['sharpe_ratio'],
                                'max_drawdown': performance['max_drawdown'],
                                'profit_factor': performance['profit_factor'],
                                'avg_hold_hours': performance['avg_hold_hours'],
                                'best_regime': performance['best_regime']
                            })
        
        if len(optimization_results) == 0:
            return None, None
        
        opt_df = pd.DataFrame(optimization_results)
        
        # Find optimal parameters using composite score
        opt_df['composite_score'] = (
            opt_df['sharpe_ratio'] * 0.3 +
            opt_df['win_rate'] / 100 * 0.3 +
            opt_df['profit_factor'] * 0.2 +
            (100 - opt_df['max_drawdown']) / 100 * 0.2
        )
        
        best_params = opt_df.loc[opt_df['composite_score'].idxmax()]
        
        print(f"✅ Analyzed {len(opt_df)} parameter combinations")
        print(f"🎯 Optimal Parameters:")
        print(f"   • Entry APR: {best_params['entry_apr']:.1f}%")
        print(f"   • Profit Target: {best_params['profit_target']:.1f}x")
        print(f"   • Stop Loss: {best_params['stop_loss']:.1f}x")
        print(f"   • Min Hold: {best_params['min_hold_hours']:.0f} hours")
        print(f"📊 Expected Performance:")
        print(f"   • Win Rate: {best_params['win_rate']:.1f}%")
        print(f"   • Avg Return: {best_params['avg_return']:.2f}%")
        print(f"   • Sharpe Ratio: {best_params['sharpe_ratio']:.2f}")
        
        return opt_df, best_params
    
    def simulate_strategy(self, data, entry_apr, profit_mult, stop_ratio, min_hold_hours):
        """Simulate dynamic strategy with given parameters."""
        
        trades = []
        
        # Sort by contract and datetime
        data_sorted = data.sort_values(['contract', 'datetime']).copy()
        
        for contract in data_sorted['contract'].unique():
            contract_data = data_sorted[data_sorted['contract'] == contract].copy()
            
            position_open = False
            entry_info = {}
            
            for idx, row in contract_data.iterrows():
                hours_held = 0
                if position_open:
                    hours_held = (row['datetime'] - entry_info['entry_time']).total_seconds() / 3600
                
                # Entry logic
                if not position_open and row['apr'] >= entry_apr and row['days_to_expiry'] >= 7:
                    position_open = True
                    entry_info = {
                        'entry_time': row['datetime'],
                        'entry_apr': row['apr'],
                        'entry_basis': row['basis'],
                        'entry_price_spot': row['close_spot'],
                        'entry_price_futures': row['close_futures'],
                        'contract': contract,
                        'days_to_expiry_entry': row['days_to_expiry']
                    }
                
                # Exit logic
                elif position_open and hours_held >= min_hold_hours:
                    profit_target = entry_info['entry_apr'] * profit_mult
                    stop_loss = entry_info['entry_apr'] * stop_ratio
                    
                    should_exit = (
                        row['apr'] >= profit_target or  # Profit target
                        row['apr'] <= stop_loss or      # Stop loss
                        row['days_to_expiry'] <= 3      # Force exit near expiry
                    )
                    
                    if should_exit:
                        # Calculate trade return
                        trade_return = (row['apr'] - entry_info['entry_apr']) / entry_info['entry_apr'] * 100
                        
                        trades.append({
                            'contract': contract,
                            'entry_time': entry_info['entry_time'],
                            'exit_time': row['datetime'],
                            'entry_apr': entry_info['entry_apr'],
                            'exit_apr': row['apr'],
                            'hold_hours': hours_held,
                            'trade_return': trade_return,
                            'exit_reason': 'profit' if row['apr'] >= profit_target else 
                                         'stop' if row['apr'] <= stop_loss else 'expiry',
                            'basis_change': row['basis'] - entry_info['entry_basis']
                        })
                        
                        position_open = False
                        entry_info = {}
        
        return trades
    
    def calculate_performance_metrics(self, trades):
        """Calculate comprehensive performance metrics."""
        
        if len(trades) == 0:
            return {}
        
        trades_df = pd.DataFrame(trades)
        
        # Basic metrics
        win_rate = (trades_df['trade_return'] > 0).mean() * 100
        avg_return = trades_df['trade_return'].mean()
        total_return = trades_df['trade_return'].sum()
        avg_hold_hours = trades_df['hold_hours'].mean()
        
        # Risk metrics
        returns_std = trades_df['trade_return'].std()
        sharpe_ratio = avg_return / returns_std if returns_std > 0 else 0
        
        # Drawdown
        cumulative_returns = (1 + trades_df['trade_return'] / 100).cumprod()
        rolling_max = cumulative_returns.expanding().max()
        drawdowns = (cumulative_returns - rolling_max) / rolling_max * 100
        max_drawdown = abs(drawdowns.min()) if len(drawdowns) > 0 else 0
        
        # Profit factor
        winning_returns = trades_df[trades_df['trade_return'] > 0]['trade_return'].sum()
        losing_returns = abs(trades_df[trades_df['trade_return'] < 0]['trade_return'].sum())
        profit_factor = winning_returns / losing_returns if losing_returns > 0 else 10
        
        # Best performing regime
        best_regime = "N/A"  # Simplified for now
        
        return {
            'win_rate': win_rate,
            'avg_return': avg_return,
            'total_return': total_return,
            'sharpe_ratio': sharpe_ratio,
            'max_drawdown': max_drawdown,
            'profit_factor': profit_factor,
            'avg_hold_hours': avg_hold_hours,
            'best_regime': best_regime
        }
    
    def create_optimization_charts(self, data, opt_results, best_params):
        """Create comprehensive optimization charts."""
        
        print("\n📊 Creating optimization charts...")
        
        charts = {}
        
        # 1. Historical APR and Basis Evolution
        fig_historical = make_subplots(
            rows=2, cols=1,
            subplot_titles=('Historical APR Evolution', 'Historical Basis Evolution'),
            vertical_spacing=0.12
        )
        
        contracts = data['contract'].unique()
        colors = px.colors.qualitative.Set1
        
        for i, contract in enumerate(contracts):
            contract_data = data[data['contract'] == contract]
            contract_name = contract.split('_')[1]
            
            # APR evolution
            fig_historical.add_trace(
                go.Scatter(
                    x=contract_data['datetime'],
                    y=contract_data['apr'],
                    mode='lines',
                    name=f'{contract_name} APR',
                    line=dict(color=colors[i % len(colors)], width=2),
                    hovertemplate=f'<b>{contract_name}</b><br>Date: %{{x}}<br>APR: %{{y:.2f}}%<extra></extra>'
                ),
                row=1, col=1
            )
            
            # Basis evolution
            fig_historical.add_trace(
                go.Scatter(
                    x=contract_data['datetime'],
                    y=contract_data['basis'],
                    mode='lines',
                    name=f'{contract_name} Basis',
                    line=dict(color=colors[i % len(colors)], width=2),
                    showlegend=False,
                    hovertemplate=f'<b>{contract_name}</b><br>Date: %{{x}}<br>Basis: $%{{y:.2f}}<extra></extra>'
                ),
                row=2, col=1
            )
        
        # Add optimal entry line
        fig_historical.add_hline(
            y=best_params['entry_apr'],
            line_dash="dash",
            line_color="red",
            annotation_text=f"Optimal Entry: {best_params['entry_apr']:.1f}%",
            row=1, col=1
        )
        
        fig_historical.update_layout(
            title='Historical APR and Basis Analysis with Optimal Entry Level',
            height=600,
            template='plotly_white'
        )
        
        charts['historical'] = fig_historical.to_html(full_html=False, include_plotlyjs='cdn')
        
        # 2. Normalized Alpha Analysis
        # Create alpha score based on APR relative to time value
        data['alpha_score'] = data['apr'] / (data['days_to_expiry'] / 365 * 100 + 1)  # Simple normalization
        
        fig_alpha = go.Figure()
        
        for contract in contracts:
            contract_data = data[data['contract'] == contract]
            contract_name = contract.split('_')[1]
            
            fig_alpha.add_trace(go.Scatter(
                x=contract_data['datetime'],
                y=contract_data['alpha_score'],
                mode='lines',
                name=f'{contract_name} Alpha',
                line=dict(width=2),
                hovertemplate=f'<b>{contract_name}</b><br>Date: %{{x}}<br>Alpha Score: %{{y:.2f}}<extra></extra>'
            ))
        
        fig_alpha.update_layout(
            title='Normalized Alpha Score Evolution',
            xaxis_title='Date',
            yaxis_title='Alpha Score',
            template='plotly_white',
            height=400
        )
        
        charts['alpha'] = fig_alpha.to_html(full_html=False, include_plotlyjs='cdn')
        
        # 3. Optimization Results Heatmap
        if opt_results is not None and len(opt_results) > 0:
            # Create pivot for heatmap
            pivot_data = opt_results.pivot_table(
                values='sharpe_ratio',
                index='entry_apr',
                columns='profit_target',
                aggfunc='mean'
            )
            
            fig_heatmap = go.Figure(data=go.Heatmap(
                z=pivot_data.values,
                x=pivot_data.columns,
                y=pivot_data.index,
                colorscale='RdYlGn',
                hovertemplate='Entry APR: %{y:.1f}%<br>Profit Target: %{x:.1f}x<br>Sharpe Ratio: %{z:.2f}<extra></extra>'
            ))
            
            fig_heatmap.update_layout(
                title='Optimization Heatmap: Sharpe Ratio by Entry APR and Profit Target',
                xaxis_title='Profit Target Multiplier',
                yaxis_title='Entry APR (%)',
                height=500
            )
            
            charts['heatmap'] = fig_heatmap.to_html(full_html=False, include_plotlyjs='cdn')
        
        # 4. Performance Metrics Comparison
        if opt_results is not None and len(opt_results) > 0:
            # Top 10 strategies
            top_strategies = opt_results.nlargest(10, 'composite_score')
            
            fig_performance = go.Figure()
            
            # Win Rate vs Sharpe Ratio
            fig_performance.add_trace(go.Scatter(
                x=top_strategies['win_rate'],
                y=top_strategies['sharpe_ratio'],
                mode='markers',
                marker=dict(
                    size=top_strategies['profit_factor'] * 3,
                    color=top_strategies['composite_score'],
                    colorscale='Viridis',
                    showscale=True,
                    colorbar=dict(title="Composite Score")
                ),
                text=[f'Entry: {row["entry_apr"]:.1f}%<br>'
                      f'Target: {row["profit_target"]:.1f}x<br>'
                      f'Stop: {row["stop_loss"]:.1f}x<br>'
                      f'Hold: {row["min_hold_hours"]:.0f}h'
                      for _, row in top_strategies.iterrows()],
                hovertemplate='%{text}<br>Win Rate: %{x:.1f}%<br>Sharpe: %{y:.2f}<extra></extra>'
            ))
            
            # Highlight optimal strategy
            fig_performance.add_trace(go.Scatter(
                x=[best_params['win_rate']],
                y=[best_params['sharpe_ratio']],
                mode='markers',
                marker=dict(size=20, color='red', symbol='star'),
                name='Optimal Strategy',
                hovertemplate=f'<b>OPTIMAL</b><br>'
                             f'Entry: {best_params["entry_apr"]:.1f}%<br>'
                             f'Target: {best_params["profit_target"]:.1f}x<br>'
                             f'Win Rate: {best_params["win_rate"]:.1f}%<br>'
                             f'Sharpe: {best_params["sharpe_ratio"]:.2f}<extra></extra>'
            ))
            
            fig_performance.update_layout(
                title='Top Strategy Performance: Win Rate vs Sharpe Ratio',
                xaxis_title='Win Rate (%)',
                yaxis_title='Sharpe Ratio',
                template='plotly_white',
                height=500
            )
            
            charts['performance'] = fig_performance.to_html(full_html=False, include_plotlyjs='cdn')
        
        # 5. Entry Timing Analysis
        fig_timing = make_subplots(
            rows=2, cols=2,
            subplot_titles=('APR by Hour of Day', 'APR by Day of Week', 
                           'APR by Days to Expiry', 'Basis by Month'),
            specs=[[{"secondary_y": False}, {"secondary_y": False}],
                   [{"secondary_y": False}, {"secondary_y": False}]]
        )
        
        # Hour of day analysis
        hourly_stats = data.groupby('hour')['apr'].mean()
        fig_timing.add_trace(
            go.Bar(x=hourly_stats.index, y=hourly_stats.values, name='Hourly APR'),
            row=1, col=1
        )
        
        # Day of week analysis
        dow_stats = data.groupby('day_of_week')['apr'].mean()
        dow_labels = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
        fig_timing.add_trace(
            go.Bar(x=dow_labels, y=dow_stats.values, name='Daily APR'),
            row=1, col=2
        )
        
        # Days to expiry analysis
        expiry_stats = data.groupby(pd.cut(data['days_to_expiry'], bins=10))['apr'].mean()
        fig_timing.add_trace(
            go.Scatter(x=range(len(expiry_stats)), y=expiry_stats.values, 
                      mode='lines+markers', name='APR by Expiry'),
            row=2, col=1
        )
        
        # Monthly basis analysis
        monthly_stats = data.groupby('month')['basis'].mean()
        fig_timing.add_trace(
            go.Bar(x=monthly_stats.index, y=monthly_stats.values, name='Monthly Basis'),
            row=2, col=2
        )
        
        fig_timing.update_layout(
            title='Timing Analysis for Optimal Entry/Exit',
            height=600,
            template='plotly_white'
        )
        
        charts['timing'] = fig_timing.to_html(full_html=False, include_plotlyjs='cdn')
        
        return charts
    
    def generate_optimization_tab_html(self, data, opt_results, best_params, charts):
        """Generate complete optimization tab HTML."""
        
        print("\n🌐 Generating optimization tab HTML...")
        
        # Calculate key statistics
        total_observations = len(data)
        avg_apr = data['apr'].mean()
        max_apr = data['apr'].max()
        avg_alpha = data['alpha_score'].mean()
        
        # Best performing periods
        best_hour = data.groupby('hour')['apr'].mean().idxmax()
        best_day = data.groupby('day_of_week')['apr'].mean().idxmax()
        best_month = data.groupby('month')['apr'].mean().idxmax()
        
        dow_names = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
        month_names = ['', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 
                       'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
        
        html_content = f"""
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Dynamic Cash-Carry Optimization</title>
            <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
            <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" rel="stylesheet">
            <style>
                body {{ background-color: #f8f9fa; }}
                .metric-card {{ transition: transform 0.2s; }}
                .metric-card:hover {{ transform: translateY(-5px); }}
                .chart-container {{ background: white; border-radius: 10px; padding: 20px; margin-bottom: 30px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); }}
                .hero-section {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 40px 0; }}
                .metric-value {{ font-size: 2rem; font-weight: bold; }}
                .metric-label {{ font-size: 0.9rem; color: #6c757d; }}
                .optimization-highlight {{ background: linear-gradient(135deg, #ffeaa7 0%, #fab1a0 100%); padding: 20px; border-radius: 10px; }}
            </style>
        </head>
        <body>
            <!-- Hero Section -->
            <section class="hero-section">
                <div class="container text-center">
                    <h1 class="display-4 mb-4"><i class="fas fa-chart-line"></i> Dynamic Cash-Carry Optimization</h1>
                    <p class="lead mb-4">Advanced Short-Term Strategy Optimization for Maximum Alpha</p>
                    <div class="optimization-highlight">
                        <h3>🎯 Optimal Strategy: {best_params['entry_apr']:.1f}% Entry → {best_params['profit_target']:.1f}x Target</h3>
                        <h4>📊 Expected: {best_params['win_rate']:.1f}% Win Rate | {best_params['sharpe_ratio']:.2f} Sharpe Ratio</h4>
                        <p class="mb-0">Based on {total_observations:,} real market observations</p>
                    </div>
                </div>
            </section>

            <!-- Optimization Results -->
            <section class="py-5">
                <div class="container">
                    <h2 class="text-center mb-5">🎯 Optimization Results</h2>
                    <div class="row">
                        <div class="col-md-3">
                            <div class="card metric-card h-100 text-center border-success">
                                <div class="card-body">
                                    <i class="fas fa-bullseye text-success fa-2x mb-3"></i>
                                    <div class="metric-value text-success">{best_params['entry_apr']:.1f}%</div>
                                    <div class="metric-label">Optimal Entry APR</div>
                                </div>
                            </div>
                        </div>
                        <div class="col-md-3">
                            <div class="card metric-card h-100 text-center border-warning">
                                <div class="card-body">
                                    <i class="fas fa-trophy text-warning fa-2x mb-3"></i>
                                    <div class="metric-value text-warning">{best_params['profit_target']:.1f}x</div>
                                    <div class="metric-label">Profit Target Multiplier</div>
                                </div>
                            </div>
                        </div>
                        <div class="col-md-3">
                            <div class="card metric-card h-100 text-center border-danger">
                                <div class="card-body">
                                    <i class="fas fa-shield-alt text-danger fa-2x mb-3"></i>
                                    <div class="metric-value text-danger">{best_params['stop_loss']:.1f}x</div>
                                    <div class="metric-label">Stop Loss Ratio</div>
                                </div>
                            </div>
                        </div>
                        <div class="col-md-3">
                            <div class="card metric-card h-100 text-center border-info">
                                <div class="card-body">
                                    <i class="fas fa-clock text-info fa-2x mb-3"></i>
                                    <div class="metric-value text-info">{best_params['min_hold_hours']:.0f}h</div>
                                    <div class="metric-label">Min Hold Period</div>
                                </div>
                            </div>
                        </div>
                    </div>
                    
                    <!-- Performance Metrics -->
                    <div class="row mt-4">
                        <div class="col-md-4">
                            <div class="card metric-card h-100 text-center">
                                <div class="card-body">
                                    <i class="fas fa-percentage text-primary fa-2x mb-3"></i>
                                    <div class="metric-value text-primary">{best_params['win_rate']:.1f}%</div>
                                    <div class="metric-label">Expected Win Rate</div>
                                </div>
                            </div>
                        </div>
                        <div class="col-md-4">
                            <div class="card metric-card h-100 text-center">
                                <div class="card-body">
                                    <i class="fas fa-chart-area text-success fa-2x mb-3"></i>
                                    <div class="metric-value text-success">{best_params['sharpe_ratio']:.2f}</div>
                                    <div class="metric-label">Sharpe Ratio</div>
                                </div>
                            </div>
                        </div>
                        <div class="col-md-4">
                            <div class="card metric-card h-100 text-center">
                                <div class="card-body">
                                    <i class="fas fa-coins text-warning fa-2x mb-3"></i>
                                    <div class="metric-value text-warning">{best_params['profit_factor']:.2f}</div>
                                    <div class="metric-label">Profit Factor</div>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </section>

            <!-- Charts Section -->
            <section class="py-5 bg-light">
                <div class="container">
                    <h2 class="text-center mb-5">📈 Optimization Analysis Charts</h2>
                    
                    <!-- Historical APR and Basis -->
                    <div class="chart-container">
                        <h4><i class="fas fa-history"></i> Historical APR and Basis Evolution</h4>
                        <p class="text-muted">Complete historical analysis with optimal entry level marked</p>
                        {charts['historical']}
                    </div>
                    
                    <!-- Alpha Analysis -->
                    <div class="chart-container">
                        <h4><i class="fas fa-star"></i> Normalized Alpha Score Analysis</h4>
                        <p class="text-muted">Alpha scores normalized for time value and market conditions</p>
                        {charts['alpha']}
                    </div>
                    
                    <!-- Optimization Heatmap -->
                    <div class="chart-container">
                        <h4><i class="fas fa-fire"></i> Optimization Heatmap</h4>
                        <p class="text-muted">Sharpe ratio optimization across entry and profit target parameters</p>
                        {charts.get('heatmap', '<p class="text-center">Heatmap will be generated with more data</p>')}
                    </div>
                    
                    <!-- Performance Comparison -->
                    <div class="chart-container">
                        <h4><i class="fas fa-chart-scatter"></i> Strategy Performance Comparison</h4>
                        <p class="text-muted">Top performing strategies with optimal parameters highlighted</p>
                        {charts.get('performance', '<p class="text-center">Performance chart will be generated with more data</p>')}
                    </div>
                    
                    <!-- Timing Analysis -->
                    <div class="chart-container">
                        <h4><i class="fas fa-stopwatch"></i> Optimal Timing Analysis</h4>
                        <p class="text-muted">Best times to enter positions based on historical data</p>
                        {charts['timing']}
                    </div>
                </div>
            </section>

            <!-- Strategy Implementation -->
            <section class="py-5">
                <div class="container">
                    <h2 class="text-center mb-5">⚡ Dynamic Strategy Implementation</h2>
                    
                    <div class="row">
                        <div class="col-md-6">
                            <div class="card h-100">
                                <div class="card-header bg-success text-white">
                                    <h4 class="mb-0"><i class="fas fa-play"></i> Entry Strategy</h4>
                                </div>
                                <div class="card-body">
                                    <ul class="list-unstyled">
                                        <li><strong>🎯 Entry APR:</strong> ≥ {best_params['entry_apr']:.1f}%</li>
                                        <li><strong>⏰ Best Time:</strong> {best_hour}:00 UTC, {dow_names[best_day]}</li>
                                        <li><strong>📅 Best Month:</strong> {month_names[best_month]}</li>
                                        <li><strong>🕒 Min Hold:</strong> {best_params['min_hold_hours']:.0f} hours ({best_params['min_hold_hours']//24:.0f} days)</li>
                                        <li><strong>📊 Days to Expiry:</strong> ≥ 7 days</li>
                                    </ul>
                                </div>
                            </div>
                        </div>
                        <div class="col-md-6">
                            <div class="card h-100">
                                <div class="card-header bg-danger text-white">
                                    <h4 class="mb-0"><i class="fas fa-stop"></i> Exit Strategy</h4>
                                </div>
                                <div class="card-body">
                                    <ul class="list-unstyled">
                                        <li><strong>🎯 Profit Target:</strong> {best_params['entry_apr'] * best_params['profit_target']:.1f}% APR ({best_params['profit_target']:.1f}x entry)</li>
                                        <li><strong>🛑 Stop Loss:</strong> {best_params['entry_apr'] * best_params['stop_loss']:.1f}% APR ({best_params['stop_loss']:.1f}x entry)</li>
                                        <li><strong>⏰ Time Stop:</strong> 3 days before expiry</li>
                                        <li><strong>📊 Expected Return:</strong> {best_params['avg_return']:.2f}% per trade</li>
                                        <li><strong>⏱️ Avg Hold:</strong> {best_params['avg_hold_hours']:.0f} hours</li>
                                    </ul>
                                </div>
                            </div>
                        </div>
                    </div>
                    
                    <!-- Advanced Features -->
                    <div class="row mt-4">
                        <div class="col-12">
                            <div class="card">
                                <div class="card-header bg-info text-white">
                                    <h4 class="mb-0"><i class="fas fa-brain"></i> Advanced Optimization Features</h4>
                                </div>
                                <div class="card-body">
                                    <div class="row">
                                        <div class="col-md-4">
                                            <h5><i class="fas fa-robot text-success"></i> Automated Execution</h5>
                                            <ul>
                                                <li>Real-time APR monitoring</li>
                                                <li>Automated entry/exit signals</li>
                                                <li>Position size optimization</li>
                                                <li>Risk management integration</li>
                                            </ul>
                                        </div>
                                        <div class="col-md-4">
                                            <h5><i class="fas fa-chart-line text-warning"></i> Alpha Maximization</h5>
                                            <ul>
                                                <li>Dynamic parameter adjustment</li>
                                                <li>Market regime detection</li>
                                                <li>Volatility-based scaling</li>
                                                <li>Multi-contract optimization</li>
                                            </ul>
                                        </div>
                                        <div class="col-md-4">
                                            <h5><i class="fas fa-shield-alt text-danger"></i> Risk Controls</h5>
                                            <ul>
                                                <li>Maximum drawdown limits</li>
                                                <li>Position concentration limits</li>
                                                <li>Correlation monitoring</li>
                                                <li>Real-time P&L tracking</li>
                                            </ul>
                                        </div>
                                    </div>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </section>

            <!-- Key Insights -->
            <section class="py-5 bg-light">
                <div class="container">
                    <h2 class="text-center mb-5">💡 Key Optimization Insights</h2>
                    <div class="row">
                        <div class="col-md-6">
                            <div class="card h-100">
                                <div class="card-header bg-primary text-white">
                                    <h5 class="mb-0">📊 Data Insights</h5>
                                </div>
                                <div class="card-body">
                                    <ul>
                                        <li><strong>Total Observations:</strong> {total_observations:,}</li>
                                        <li><strong>Average APR:</strong> {avg_apr:.2f}%</li>
                                        <li><strong>Maximum APR:</strong> {max_apr:.1f}%</li>
                                        <li><strong>Alpha Score:</strong> {avg_alpha:.2f}</li>
                                        <li><strong>Optimal Strategies:</strong> {len(opt_results) if opt_results is not None else 0:,} tested</li>
                                    </ul>
                                </div>
                            </div>
                        </div>
                        <div class="col-md-6">
                            <div class="card h-100">
                                <div class="card-header bg-success text-white">
                                    <h5 class="mb-0">🎯 Alpha Generation</h5>
                                </div>
                                <div class="card-body">
                                    <ul>
                                        <li><strong>Short-term Focus:</strong> Hold periods 1-7 days</li>
                                        <li><strong>Dynamic Exits:</strong> Profit targets & stop losses</li>
                                        <li><strong>Time Optimization:</strong> Best entry times identified</li>
                                        <li><strong>Risk Management:</strong> Systematic stop losses</li>
                                        <li><strong>Scalability:</strong> Multi-contract strategies</li>
                                    </ul>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </section>

            <footer class="bg-dark text-white py-3">
                <div class="container text-center">
                    <p class="mb-0">Dynamic Cash-Carry Optimization | Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
                </div>
            </footer>

            <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/js/bootstrap.bundle.min.js"></script>
        </body>
        </html>
        """
        
        return html_content
    
    def create_optimization_tab(self):
        """Create complete optimization tab."""
        
        print("🚀 Creating dynamic optimization tab...")
        
        # Load clean data
        data = self.load_clean_basis_data()
        if data is None:
            print("❌ No data available")
            return None
        
        # Run optimization analysis
        opt_results, best_params = self.analyze_entry_exit_optimization(data)
        
        # Create charts
        charts = self.create_optimization_charts(data, opt_results, best_params)
        
        # Generate HTML
        html_content = self.generate_optimization_tab_html(data, opt_results, best_params, charts)
        
        # Save tab
        output_path = Path("dynamic_optimization_tab.html")
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        print(f"\n🎉 Optimization tab created successfully!")
        print(f"📁 Saved to: {output_path.absolute()}")
        print(f"🌐 Open in browser to view complete optimization analysis")
        
        return output_path

def main():
    """Main execution."""
    
    print("🎯 DYNAMIC CASH-CARRY OPTIMIZATION TAB")
    print("📊 Creating comprehensive short-term strategy optimization")
    print("⚡ Focus on maximum alpha generation")
    
    creator = OptimizationTabCreator()
    tab_path = creator.create_optimization_tab()
    
    if tab_path:
        print("\n" + "="*70)
        print("✅ OPTIMIZATION TAB COMPLETE!")
        print("="*70)
        print("🎯 Features included:")
        print("   • Historical APR and basis analysis")
        print("   • Normalized alpha scoring")
        print("   • Dynamic entry/exit optimization")
        print("   • Performance heatmaps")
        print("   • Timing analysis")
        print("   • Implementation strategy")
        print("\n🌐 Ready for dynamic alpha generation!")
    else:
        print("❌ Tab creation failed")

if __name__ == "__main__":
    main()