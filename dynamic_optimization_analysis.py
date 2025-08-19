#!/usr/bin/env python3
"""
Dynamic Cash-Carry Optimization Analysis
=======================================
Advanced analysis for short-term dynamic strategy optimization.
"""

import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import plotly.figure_factory as ff
from pathlib import Path
from datetime import datetime, timedelta
import json
from scipy import stats as scipy_stats, optimize
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
import warnings
warnings.filterwarnings('ignore')

class DynamicCashCarryOptimizer:
    """Advanced optimization for dynamic cash-carry strategies."""
    
    def __init__(self):
        self.quarterly_dir = Path("quarterly_15m_data")
        self.spot_dir = Path("spot_15m_data")
        self.output_dir = Path("dynamic_optimization")
        self.output_dir.mkdir(exist_ok=True)
        
        print("🎯 DYNAMIC CASH-CARRY OPTIMIZATION ANALYZER")
        print("📊 Advanced alpha generation through optimal timing")
        
    def load_basis_data(self):
        """Load and process all basis data for optimization."""
        
        print("\n📊 Loading data for dynamic optimization...")
        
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
        
        # Load and calculate basis for all contracts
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
                'close': 'last',
                'volume': 'sum'
            }).dropna()
            
            fut_hourly = fut_overlap.set_index('datetime').resample('1H').agg({
                'close': 'last',
                'volume': 'sum',
                'expiry': 'first'
            }).dropna()
            
            # Merge
            merged = pd.merge(spot_hourly, fut_hourly, 
                            left_index=True, right_index=True,
                            suffixes=('_spot', '_futures'))
            
            if len(merged) == 0:
                continue
            
            merged = merged.reset_index()
            
            # Calculate comprehensive metrics
            merged['basis'] = merged['close_futures'] - merged['close_spot']
            merged['basis_pct'] = (merged['basis'] / merged['close_spot']) * 100
            merged['days_to_expiry'] = (merged['expiry'] - merged['datetime']).dt.days
            merged['years_to_expiry'] = merged['days_to_expiry'] / 365.25
            merged['hours_to_expiry'] = merged['days_to_expiry'] * 24
            
            # Filter valid periods
            merged = merged[(merged['days_to_expiry'] > 0) & (merged['days_to_expiry'] < 400)]
            
            if len(merged) == 0:
                continue
            
            # Calculate APR and additional metrics
            merged['apr'] = ((merged['close_futures'] / merged['close_spot'] - 1) / 
                           merged['years_to_expiry']) * 100
            merged = merged[merged['apr'].abs() < 500]
            
            if len(merged) == 0:
                continue
            
            # Add technical indicators for optimization
            merged['spot_returns'] = merged['close_spot'].pct_change()
            merged['basis_change'] = merged['basis'].diff()
            merged['apr_change'] = merged['apr'].diff()
            merged['volatility'] = merged['spot_returns'].rolling(24).std() * np.sqrt(24)  # 24h vol
            merged['volume_ratio'] = merged['volume_futures'] / merged['volume_spot']
            
            # Time-based features
            merged['hour'] = merged['datetime'].dt.hour
            merged['day_of_week'] = merged['datetime'].dt.dayofweek
            merged['days_since_start'] = (merged['datetime'] - merged['datetime'].min()).dt.days
            
            # Contract metadata
            merged['contract'] = contract
            merged['contract_quarter'] = f"{year}Q{(month-1)//3 + 1}"
            
            all_basis_data.append(merged)
            print(f"✅ {contract}: {len(merged):,} enhanced data points")
        
        if len(all_basis_data) == 0:
            return None
        
        # Combine all data
        combined_data = pd.concat(all_basis_data, ignore_index=True)
        combined_data = combined_data.dropna()
        
        print(f"✅ Combined dataset: {len(combined_data):,} total observations")
        
        return combined_data
    
    def normalize_and_analyze_alpha(self, data):
        """Normalize data and identify alpha patterns."""
        
        print("\n🧮 Normalizing data and analyzing alpha patterns...")
        
        # Create normalized features
        scaler = StandardScaler()
        
        # Features for normalization
        features = ['apr', 'basis_pct', 'days_to_expiry', 'volatility', 'volume_ratio']
        data_features = data[features].dropna()
        
        # Normalize
        normalized_features = scaler.fit_transform(data_features)
        normalized_df = pd.DataFrame(normalized_features, columns=[f'{col}_norm' for col in features],
                                   index=data_features.index)
        
        # Combine with original data
        data_with_norm = pd.concat([data.loc[data_features.index], normalized_df], axis=1)
        
        # Alpha score calculation (combination of APR and risk-adjusted metrics)
        data_with_norm['alpha_score'] = (
            data_with_norm['apr_norm'] * 0.4 +  # Primary weight on APR
            (data_with_norm['basis_pct_norm'] * 0.2) +  # Basis strength
            (-data_with_norm['volatility_norm'] * 0.2) +  # Lower vol = better
            (data_with_norm['days_to_expiry_norm'] * 0.2)  # Time preference
        )
        
        # Regime classification using clustering
        cluster_features = ['apr_norm', 'volatility_norm', 'days_to_expiry_norm']
        kmeans = KMeans(n_clusters=4, random_state=42)
        data_with_norm['regime'] = kmeans.fit_predict(data_with_norm[cluster_features])
        
        # Label regimes
        regime_labels = {0: 'Low Vol/Low APR', 1: 'High Vol/Low APR', 
                        2: 'Low Vol/High APR', 3: 'High Vol/High APR'}
        data_with_norm['regime_label'] = data_with_norm['regime'].map(regime_labels)
        
        print(f"✅ Normalized {len(data_with_norm)} observations")
        print(f"📊 Identified {len(regime_labels)} market regimes")
        
        return data_with_norm, scaler
    
    def optimize_entry_exit_timing(self, data):
        """Optimize entry and exit timing for maximum alpha."""
        
        print("\n🎯 Optimizing entry/exit timing...")
        
        # Define optimization parameters
        entry_apr_range = np.arange(1, 20, 0.5)
        exit_profit_range = np.arange(1.2, 3.0, 0.1)  # Profit take multipliers
        min_hold_days_range = np.arange(1, 30, 1)
        
        optimization_results = []
        
        # Test different parameter combinations
        for entry_apr in entry_apr_range:
            for exit_mult in exit_profit_range:
                for min_hold in min_hold_days_range:
                    
                    # Simulate strategy
                    trades = self.simulate_dynamic_strategy(data, entry_apr, exit_mult, min_hold)
                    
                    if len(trades) > 10:  # Minimum trades for validity
                        performance = self.calculate_strategy_performance(trades)
                        
                        optimization_results.append({
                            'entry_apr': entry_apr,
                            'exit_multiplier': exit_mult,
                            'min_hold_days': min_hold,
                            'total_trades': len(trades),
                            'win_rate': performance['win_rate'],
                            'avg_return': performance['avg_return'],
                            'sharpe_ratio': performance['sharpe_ratio'],
                            'total_return': performance['total_return'],
                            'max_drawdown': performance['max_drawdown'],
                            'profit_factor': performance['profit_factor'],
                            'avg_hold_days': performance['avg_hold_days']
                        })
        
        optimization_df = pd.DataFrame(optimization_results)
        
        if len(optimization_df) == 0:
            return None, None
        
        # Find optimal parameters using multiple criteria
        optimization_df['composite_score'] = (
            optimization_df['sharpe_ratio'] * 0.3 +
            optimization_df['win_rate'] * 0.25 +
            optimization_df['avg_return'] * 0.25 +
            (1 / optimization_df['max_drawdown']) * 0.2
        )
        
        optimal_params = optimization_df.loc[optimization_df['composite_score'].idxmax()]
        
        print(f"✅ Tested {len(optimization_df)} parameter combinations")
        print(f"🎯 Optimal Entry APR: {optimal_params['entry_apr']:.1f}%")
        print(f"🎯 Optimal Exit Multiplier: {optimal_params['exit_multiplier']:.1f}x")
        print(f"🎯 Optimal Min Hold: {optimal_params['min_hold_days']:.0f} days")
        print(f"📊 Expected Performance:")
        print(f"   • Win Rate: {optimal_params['win_rate']:.1f}%")
        print(f"   • Avg Return: {optimal_params['avg_return']:.2f}%")
        print(f"   • Sharpe Ratio: {optimal_params['sharpe_ratio']:.2f}")
        
        return optimization_df, optimal_params
    
    def simulate_dynamic_strategy(self, data, entry_apr_threshold, exit_multiplier, min_hold_days):
        """Simulate dynamic strategy with given parameters."""
        
        # Sort by datetime for sequential processing
        data_sorted = data.sort_values(['contract', 'datetime']).copy()
        
        trades = []
        
        for contract in data_sorted['contract'].unique():
            contract_data = data_sorted[data_sorted['contract'] == contract].copy()
            
            in_position = False
            entry_apr = None
            entry_date = None
            entry_basis = None
            
            for idx, row in contract_data.iterrows():
                current_apr = row['apr']
                current_date = row['datetime']
                current_basis = row['basis']
                days_held = 0 if entry_date is None else (current_date - entry_date).days
                
                # Entry logic
                if not in_position and current_apr >= entry_apr_threshold and row['days_to_expiry'] >= min_hold_days:
                    in_position = True
                    entry_apr = current_apr
                    entry_date = current_date
                    entry_basis = current_basis
                
                # Exit logic
                elif in_position and days_held >= min_hold_days:
                    # Exit if APR target hit or stop loss
                    target_apr = entry_apr * exit_multiplier
                    
                    if (current_apr >= target_apr or  # Profit take
                        current_apr <= entry_apr * 0.5 or  # Stop loss (50% of entry)
                        row['days_to_expiry'] <= 7):  # Force exit near expiry
                        
                        # Record trade
                        trades.append({
                            'contract': contract,
                            'entry_date': entry_date,
                            'exit_date': current_date,
                            'entry_apr': entry_apr,
                            'exit_apr': current_apr,
                            'entry_basis': entry_basis,
                            'exit_basis': current_basis,
                            'hold_days': days_held,
                            'return_pct': (current_apr / entry_apr - 1) * 100,
                            'apr_change': current_apr - entry_apr,
                            'basis_change': current_basis - entry_basis
                        })
                        
                        in_position = False
                        entry_apr = None
                        entry_date = None
                        entry_basis = None
        
        return trades
    
    def calculate_strategy_performance(self, trades):
        """Calculate comprehensive strategy performance metrics."""
        
        if len(trades) == 0:
            return {}
        
        trades_df = pd.DataFrame(trades)
        
        # Basic metrics
        win_rate = (trades_df['return_pct'] > 0).mean() * 100
        avg_return = trades_df['return_pct'].mean()
        total_return = trades_df['return_pct'].sum()
        
        # Risk metrics
        returns_std = trades_df['return_pct'].std()
        sharpe_ratio = avg_return / returns_std if returns_std > 0 else 0
        
        # Drawdown calculation
        cumulative_returns = (1 + trades_df['return_pct'] / 100).cumprod()
        rolling_max = cumulative_returns.expanding().max()
        drawdowns = (cumulative_returns - rolling_max) / rolling_max * 100
        max_drawdown = abs(drawdowns.min()) if len(drawdowns) > 0 else 0
        
        # Profit factor
        winning_trades = trades_df[trades_df['return_pct'] > 0]['return_pct'].sum()
        losing_trades = abs(trades_df[trades_df['return_pct'] < 0]['return_pct'].sum())
        profit_factor = winning_trades / losing_trades if losing_trades > 0 else float('inf')
        
        # Timing metrics
        avg_hold_days = trades_df['hold_days'].mean()
        
        return {
            'win_rate': win_rate,
            'avg_return': avg_return,
            'total_return': total_return,
            'sharpe_ratio': sharpe_ratio,
            'max_drawdown': max_drawdown,
            'profit_factor': profit_factor,
            'avg_hold_days': avg_hold_days,
            'total_trades': len(trades)
        }
    
    def create_optimization_charts(self, data, optimization_results, optimal_params):
        """Create comprehensive optimization visualization charts."""
        
        print("\n📊 Creating optimization charts...")
        
        charts = {}
        
        # 1. Historical APR and Basis Evolution
        fig_history = make_subplots(
            rows=2, cols=1,
            subplot_titles=('Historical APR Evolution', 'Historical Basis Evolution'),
            vertical_spacing=0.1
        )
        
        # APR by contract
        contracts = data['contract'].unique()
        colors = px.colors.qualitative.Set1
        
        for i, contract in enumerate(contracts):
            contract_data = data[data['contract'] == contract]
            
            fig_history.add_trace(
                go.Scatter(
                    x=contract_data['datetime'],
                    y=contract_data['apr'],
                    mode='lines',
                    name=f'{contract.split("_")[1]} APR',
                    line=dict(color=colors[i % len(colors)], width=2),
                    hovertemplate=f'<b>{contract.split("_")[1]}</b><br>Date: %{{x}}<br>APR: %{{y:.2f}}%<extra></extra>'
                ),
                row=1, col=1
            )
            
            fig_history.add_trace(
                go.Scatter(
                    x=contract_data['datetime'],
                    y=contract_data['basis'],
                    mode='lines',
                    name=f'{contract.split("_")[1]} Basis',
                    line=dict(color=colors[i % len(colors)], width=2),
                    showlegend=False,
                    hovertemplate=f'<b>{contract.split("_")[1]}</b><br>Date: %{{x}}<br>Basis: $%{{y:.2f}}<extra></extra>'
                ),
                row=2, col=1
            )
        
        # Add optimal entry line
        fig_history.add_hline(
            y=optimal_params['entry_apr'], 
            line_dash="dash", 
            line_color="red",
            annotation_text=f"Optimal Entry: {optimal_params['entry_apr']:.1f}%",
            row=1, col=1
        )
        
        fig_history.update_layout(
            title='Historical APR and Basis Analysis',
            height=600,
            template='plotly_white'
        )
        
        charts['historical_evolution'] = fig_history.to_html(full_html=False, include_plotlyjs='cdn')
        
        # 2. Alpha Score Distribution by Regime
        fig_alpha = go.Figure()
        
        for regime in data['regime_label'].unique():
            regime_data = data[data['regime_label'] == regime]
            
            fig_alpha.add_trace(go.Histogram(
                x=regime_data['alpha_score'],
                name=regime,
                opacity=0.7,
                nbinsx=30,
                hovertemplate=f'<b>{regime}</b><br>Alpha Score: %{{x:.2f}}<br>Count: %{{y}}<extra></extra>'
            ))
        
        fig_alpha.update_layout(
            title='Alpha Score Distribution by Market Regime',
            xaxis_title='Normalized Alpha Score',
            yaxis_title='Frequency',
            template='plotly_white',
            height=400
        )
        
        charts['alpha_distribution'] = fig_alpha.to_html(full_html=False, include_plotlyjs='cdn')
        
        # 3. Optimization Surface (3D)
        if optimization_results is not None and len(optimization_results) > 0:
            opt_df = optimization_results
            
            # Create 3D surface for Sharpe ratio optimization
            fig_3d = go.Figure(data=[go.Scatter3d(
                x=opt_df['entry_apr'],
                y=opt_df['exit_multiplier'],
                z=opt_df['min_hold_days'],
                mode='markers',
                marker=dict(
                    size=5,
                    color=opt_df['sharpe_ratio'],
                    colorscale='Viridis',
                    showscale=True,
                    colorbar=dict(title="Sharpe Ratio")
                ),
                text=[f'Entry APR: {row["entry_apr"]:.1f}%<br>'
                      f'Exit Mult: {row["exit_multiplier"]:.1f}x<br>'
                      f'Min Hold: {row["min_hold_days"]:.0f} days<br>'
                      f'Sharpe: {row["sharpe_ratio"]:.2f}<br>'
                      f'Win Rate: {row["win_rate"]:.1f}%'
                      for _, row in opt_df.iterrows()],
                hovertemplate='%{text}<extra></extra>'
            )])
            
            # Highlight optimal point
            fig_3d.add_trace(go.Scatter3d(
                x=[optimal_params['entry_apr']],
                y=[optimal_params['exit_multiplier']],
                z=[optimal_params['min_hold_days']],
                mode='markers',
                marker=dict(size=15, color='red', symbol='diamond'),
                name='Optimal Parameters',
                hovertemplate=f'<b>OPTIMAL</b><br>'
                             f'Entry APR: {optimal_params["entry_apr"]:.1f}%<br>'
                             f'Exit Mult: {optimal_params["exit_multiplier"]:.1f}x<br>'
                             f'Min Hold: {optimal_params["min_hold_days"]:.0f} days<br>'
                             f'Sharpe: {optimal_params["sharpe_ratio"]:.2f}<extra></extra>'
            ))
            
            fig_3d.update_layout(
                title='Strategy Optimization Surface (Sharpe Ratio)',
                scene=dict(
                    xaxis_title='Entry APR (%)',
                    yaxis_title='Exit Multiplier',
                    zaxis_title='Min Hold Days'
                ),
                height=600
            )
            
            charts['optimization_3d'] = fig_3d.to_html(full_html=False, include_plotlyjs='cdn')
        
        # 4. Performance Heatmap
        if optimization_results is not None and len(optimization_results) > 0:
            # Create heatmap for entry APR vs exit multiplier
            pivot_data = opt_df.pivot_table(
                values='sharpe_ratio',
                index='entry_apr',
                columns='exit_multiplier',
                aggfunc='mean'
            )
            
            fig_heatmap = go.Figure(data=go.Heatmap(
                z=pivot_data.values,
                x=pivot_data.columns,
                y=pivot_data.index,
                colorscale='RdYlGn',
                hovertemplate='Entry APR: %{y:.1f}%<br>Exit Mult: %{x:.1f}x<br>Sharpe: %{z:.2f}<extra></extra>'
            ))
            
            fig_heatmap.update_layout(
                title='Sharpe Ratio Heatmap: Entry APR vs Exit Multiplier',
                xaxis_title='Exit Multiplier',
                yaxis_title='Entry APR (%)',
                height=500
            )
            
            charts['performance_heatmap'] = fig_heatmap.to_html(full_html=False, include_plotlyjs='cdn')
        
        # 5. Regime Analysis
        regime_stats = data.groupby('regime_label').agg({
            'apr': ['mean', 'std', 'count'],
            'alpha_score': ['mean', 'std'],
            'volatility': 'mean',
            'days_to_expiry': 'mean'
        }).round(2)
        
        # Flatten column names
        regime_stats.columns = ['_'.join(col).strip() for col in regime_stats.columns.values]
        regime_stats = regime_stats.reset_index()
        
        # Create regime comparison chart
        fig_regime = go.Figure()
        
        for metric in ['apr_mean', 'alpha_score_mean', 'volatility_mean']:
            fig_regime.add_trace(go.Bar(
                name=metric.replace('_', ' ').title(),
                x=regime_stats['regime_label'],
                y=regime_stats[metric],
                hovertemplate=f'<b>%{{x}}</b><br>{metric}: %{{y:.2f}}<extra></extra>'
            ))
        
        fig_regime.update_layout(
            title='Performance Metrics by Market Regime',
            xaxis_title='Market Regime',
            yaxis_title='Value',
            template='plotly_white',
            height=400
        )
        
        charts['regime_analysis'] = fig_regime.to_html(full_html=False, include_plotlyjs='cdn')
        
        # 6. Optimal Entry/Exit Timing Analysis
        fig_timing = make_subplots(
            rows=2, cols=2,
            subplot_titles=('APR vs Days to Expiry', 'Alpha Score vs Hour of Day',
                           'Win Rate by Entry APR', 'Returns by Hold Period'),
            specs=[[{"secondary_y": False}, {"secondary_y": False}],
                   [{"secondary_y": False}, {"secondary_y": False}]]
        )
        
        # APR vs Days to Expiry (colored by alpha score)
        fig_timing.add_trace(
            go.Scatter(
                x=data['days_to_expiry'],
                y=data['apr'],
                mode='markers',
                marker=dict(
                    color=data['alpha_score'],
                    colorscale='Viridis',
                    size=4,
                    showscale=True
                ),
                name='APR vs Days',
                hovertemplate='Days to Expiry: %{x}<br>APR: %{y:.2f}%<br>Alpha Score: %{marker.color:.2f}<extra></extra>'
            ),
            row=1, col=1
        )
        
        # Alpha score by hour
        hourly_alpha = data.groupby('hour')['alpha_score'].mean()
        fig_timing.add_trace(
            go.Scatter(
                x=hourly_alpha.index,
                y=hourly_alpha.values,
                mode='lines+markers',
                name='Hourly Alpha',
                line=dict(color='orange', width=3),
                hovertemplate='Hour: %{x}<br>Avg Alpha Score: %{y:.2f}<extra></extra>'
            ),
            row=1, col=2
        )
        
        # Win rate by entry APR (from optimization results)
        if optimization_results is not None and len(optimization_results) > 0:
            entry_apr_stats = opt_df.groupby('entry_apr')['win_rate'].mean()
            fig_timing.add_trace(
                go.Scatter(
                    x=entry_apr_stats.index,
                    y=entry_apr_stats.values,
                    mode='lines+markers',
                    name='Win Rate',
                    line=dict(color='green', width=3),
                    hovertemplate='Entry APR: %{x:.1f}%<br>Avg Win Rate: %{y:.1f}%<extra></extra>'
                ),
                row=2, col=1
            )
            
            # Returns by hold period
            hold_returns = opt_df.groupby('min_hold_days')['avg_return'].mean()
            fig_timing.add_trace(
                go.Scatter(
                    x=hold_returns.index,
                    y=hold_returns.values,
                    mode='lines+markers',
                    name='Avg Return',
                    line=dict(color='purple', width=3),
                    hovertemplate='Min Hold Days: %{x}<br>Avg Return: %{y:.2f}%<extra></extra>'
                ),
                row=2, col=2
            )
        
        fig_timing.update_layout(
            title='Optimal Timing Analysis',
            height=600,
            template='plotly_white'
        )
        
        charts['timing_analysis'] = fig_timing.to_html(full_html=False, include_plotlyjs='cdn')
        
        return charts
    
    def generate_optimization_tab_html(self, data, optimization_results, optimal_params, charts):
        """Generate HTML for optimization tab."""
        
        print("\n🌐 Generating optimization tab HTML...")
        
        # Calculate summary statistics
        total_observations = len(data)
        avg_apr = data['apr'].mean()
        max_apr = data['apr'].max()
        alpha_score_avg = data['alpha_score'].mean()
        
        # Regime statistics
        regime_counts = data['regime_label'].value_counts()
        best_regime = data.groupby('regime_label')['alpha_score'].mean().idxmax()
        
        # Optimization summary
        if optimization_results is not None:
            total_combinations = len(optimization_results)
            best_sharpe = optimal_params['sharpe_ratio']
            best_win_rate = optimal_params['win_rate']
            expected_trades_per_year = optimal_params['total_trades'] * (365 / data['days_since_start'].max())
        else:
            total_combinations = 0
            best_sharpe = 0
            best_win_rate = 0
            expected_trades_per_year = 0
        
        html_content = f"""
        <!-- Dynamic Optimization Tab Content -->
        <div class="tab-pane fade" id="optimization" role="tabpanel">
            <!-- Hero Section -->
            <div class="hero-section-small bg-gradient-info text-white py-4 mb-4">
                <div class="container text-center">
                    <h2><i class="fas fa-chart-line"></i> Dynamic Cash-Carry Optimization</h2>
                    <p class="lead mb-0">Advanced alpha generation through optimal entry/exit timing</p>
                </div>
            </div>

            <!-- Key Optimization Metrics -->
            <div class="container mb-4">
                <div class="row">
                    <div class="col-md-3">
                        <div class="card metric-card h-100 text-center border-success">
                            <div class="card-body">
                                <i class="fas fa-bullseye text-success fa-2x mb-3"></i>
                                <div class="metric-value text-success">{optimal_params['entry_apr']:.1f}%</div>
                                <div class="metric-label">Optimal Entry APR</div>
                            </div>
                        </div>
                    </div>
                    <div class="col-md-3">
                        <div class="card metric-card h-100 text-center border-warning">
                            <div class="card-body">
                                <i class="fas fa-trophy text-warning fa-2x mb-3"></i>
                                <div class="metric-value text-warning">{optimal_params['exit_multiplier']:.1f}x</div>
                                <div class="metric-label">Optimal Exit Multiplier</div>
                            </div>
                        </div>
                    </div>
                    <div class="col-md-3">
                        <div class="card metric-card h-100 text-center border-info">
                            <div class="card-body">
                                <i class="fas fa-clock text-info fa-2x mb-3"></i>
                                <div class="metric-value text-info">{optimal_params['min_hold_days']:.0f}</div>
                                <div class="metric-label">Optimal Min Hold (Days)</div>
                            </div>
                        </div>
                    </div>
                    <div class="col-md-3">
                        <div class="card metric-card h-100 text-center border-primary">
                            <div class="card-body">
                                <i class="fas fa-chart-area text-primary fa-2x mb-3"></i>
                                <div class="metric-value text-primary">{best_sharpe:.2f}</div>
                                <div class="metric-label">Optimized Sharpe Ratio</div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>

            <!-- Strategy Performance Metrics -->
            <div class="container mb-4">
                <div class="card">
                    <div class="card-header bg-success text-white">
                        <h4 class="mb-0"><i class="fas fa-rocket"></i> Optimized Strategy Performance</h4>
                    </div>
                    <div class="card-body">
                        <div class="row">
                            <div class="col-md-4">
                                <h5><i class="fas fa-percentage text-success"></i> Return Metrics</h5>
                                <ul class="list-unstyled">
                                    <li><strong>Expected Win Rate:</strong> {best_win_rate:.1f}%</li>
                                    <li><strong>Average Return per Trade:</strong> {optimal_params['avg_return']:.2f}%</li>
                                    <li><strong>Profit Factor:</strong> {optimal_params['profit_factor']:.2f}</li>
                                    <li><strong>Average Hold Period:</strong> {optimal_params['avg_hold_days']:.1f} days</li>
                                </ul>
                            </div>
                            <div class="col-md-4">
                                <h5><i class="fas fa-shield-alt text-warning"></i> Risk Metrics</h5>
                                <ul class="list-unstyled">
                                    <li><strong>Maximum Drawdown:</strong> {optimal_params['max_drawdown']:.2f}%</li>
                                    <li><strong>Sharpe Ratio:</strong> {best_sharpe:.2f}</li>
                                    <li><strong>Total Trades Analyzed:</strong> {optimal_params['total_trades']}</li>
                                    <li><strong>Est. Trades/Year:</strong> {expected_trades_per_year:.0f}</li>
                                </ul>
                            </div>
                            <div class="col-md-4">
                                <h5><i class="fas fa-cogs text-info"></i> Optimization Stats</h5>
                                <ul class="list-unstyled">
                                    <li><strong>Combinations Tested:</strong> {total_combinations:,}</li>
                                    <li><strong>Data Points:</strong> {total_observations:,}</li>
                                    <li><strong>Best Regime:</strong> {best_regime}</li>
                                    <li><strong>Alpha Score:</strong> {alpha_score_avg:.2f}</li>
                                </ul>
                            </div>
                        </div>
                    </div>
                </div>
            </div>

            <!-- Historical Analysis -->
            <div class="container mb-4">
                <div class="chart-container">
                    <h4><i class="fas fa-history"></i> Historical APR and Basis Evolution</h4>
                    <p class="text-muted">Complete historical analysis with optimal entry levels identified</p>
                    {charts['historical_evolution']}
                </div>
            </div>

            <!-- Alpha Distribution -->
            <div class="container mb-4">
                <div class="chart-container">
                    <h4><i class="fas fa-chart-bar"></i> Alpha Score Distribution by Market Regime</h4>
                    <p class="text-muted">Normalized alpha scores across different market conditions</p>
                    {charts['alpha_distribution']}
                </div>
            </div>

            <!-- Optimization Surface -->
            <div class="container mb-4">
                <div class="chart-container">
                    <h4><i class="fas fa-cube"></i> 3D Optimization Surface</h4>
                    <p class="text-muted">Interactive 3D visualization of parameter optimization (Sharpe ratio)</p>
                    {charts.get('optimization_3d', '<p class="text-center">3D chart not available</p>')}
                </div>
            </div>

            <!-- Performance Heatmap -->
            <div class="container mb-4">
                <div class="chart-container">
                    <h4><i class="fas fa-fire"></i> Performance Heatmap</h4>
                    <p class="text-muted">Sharpe ratio optimization across entry and exit parameters</p>
                    {charts.get('performance_heatmap', '<p class="text-center">Heatmap not available</p>')}
                </div>
            </div>

            <!-- Regime Analysis -->
            <div class="container mb-4">
                <div class="chart-container">
                    <h4><i class="fas fa-layer-group"></i> Market Regime Analysis</h4>
                    <p class="text-muted">Performance characteristics across different market regimes</p>
                    {charts['regime_analysis']}
                </div>
            </div>

            <!-- Timing Analysis -->
            <div class="container mb-4">
                <div class="chart-container">
                    <h4><i class="fas fa-stopwatch"></i> Optimal Timing Analysis</h4>
                    <p class="text-muted">Advanced timing optimization for entry and exit decisions</p>
                    {charts['timing_analysis']}
                </div>
            </div>

            <!-- Dynamic Strategy Rules -->
            <div class="container mb-4">
                <div class="card">
                    <div class="card-header bg-primary text-white">
                        <h4 class="mb-0"><i class="fas fa-brain"></i> Optimized Dynamic Strategy Rules</h4>
                    </div>
                    <div class="card-body">
                        <div class="row">
                            <div class="col-md-6">
                                <h5><i class="fas fa-play text-success"></i> Entry Conditions</h5>
                                <div class="alert alert-success">
                                    <ul class="mb-0">
                                        <li><strong>APR Threshold:</strong> ≥ {optimal_params['entry_apr']:.1f}%</li>
                                        <li><strong>Days to Expiry:</strong> ≥ {optimal_params['min_hold_days']:.0f} days</li>
                                        <li><strong>Market Regime:</strong> Prefer "{best_regime}"</li>
                                        <li><strong>Position Size:</strong> Risk-adjusted based on volatility</li>
                                    </ul>
                                </div>
                            </div>
                            <div class="col-md-6">
                                <h5><i class="fas fa-stop text-danger"></i> Exit Conditions</h5>
                                <div class="alert alert-warning">
                                    <ul class="mb-0">
                                        <li><strong>Profit Target:</strong> APR ≥ {optimal_params['entry_apr'] * optimal_params['exit_multiplier']:.1f}% ({optimal_params['exit_multiplier']:.1f}x entry)</li>
                                        <li><strong>Stop Loss:</strong> APR < {optimal_params['entry_apr'] * 0.5:.1f}% (50% of entry)</li>
                                        <li><strong>Time Decay:</strong> Force exit at 7 days to expiry</li>
                                        <li><strong>Risk Management:</strong> Monitor basis convergence</li>
                                    </ul>
                                </div>
                            </div>
                        </div>

                        <div class="row mt-4">
                            <div class="col-12">
                                <h5><i class="fas fa-lightbulb text-info"></i> Advanced Alpha Generation Tips</h5>
                                <div class="alert alert-info">
                                    <div class="row">
                                        <div class="col-md-6">
                                            <ul class="mb-0">
                                                <li><strong>Regime Awareness:</strong> Higher allocation during "{best_regime}" periods</li>
                                                <li><strong>Volatility Scaling:</strong> Reduce size during high volatility</li>
                                                <li><strong>Time Decay:</strong> Prefer entries with 30+ days remaining</li>
                                            </ul>
                                        </div>
                                        <div class="col-md-6">
                                            <ul class="mb-0">
                                                <li><strong>Portfolio Balance:</strong> Max 25% per contract</li>
                                                <li><strong>Rolling Strategy:</strong> Continuously monitor all contracts</li>
                                                <li><strong>Risk Overlay:</strong> Adjust for market conditions</li>
                                            </ul>
                                        </div>
                                    </div>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>

            <!-- Implementation Checklist -->
            <div class="container mb-4">
                <div class="card">
                    <div class="card-header bg-dark text-white">
                        <h4 class="mb-0"><i class="fas fa-tasks"></i> Implementation Checklist</h4>
                    </div>
                    <div class="card-body">
                        <div class="row">
                            <div class="col-md-4">
                                <h5>🔧 Setup Phase</h5>
                                <div class="form-check">
                                    <input class="form-check-input" type="checkbox" id="setup1">
                                    <label class="form-check-label" for="setup1">Monitor real-time APR feeds</label>
                                </div>
                                <div class="form-check">
                                    <input class="form-check-input" type="checkbox" id="setup2">
                                    <label class="form-check-label" for="setup2">Set entry alerts at {optimal_params['entry_apr']:.1f}%</label>
                                </div>
                                <div class="form-check">
                                    <input class="form-check-input" type="checkbox" id="setup3">
                                    <label class="form-check-label" for="setup3">Configure position sizing rules</label>
                                </div>
                                <div class="form-check">
                                    <input class="form-check-input" type="checkbox" id="setup4">
                                    <label class="form-check-label" for="setup4">Test on paper trading first</label>
                                </div>
                            </div>
                            <div class="col-md-4">
                                <h5>⚡ Execution Phase</h5>
                                <div class="form-check">
                                    <input class="form-check-input" type="checkbox" id="exec1">
                                    <label class="form-check-label" for="exec1">Enter positions systematically</label>
                                </div>
                                <div class="form-check">
                                    <input class="form-check-input" type="checkbox" id="exec2">
                                    <label class="form-check-label" for="exec2">Monitor basis convergence daily</label>
                                </div>
                                <div class="form-check">
                                    <input class="form-check-input" type="checkbox" id="exec3">
                                    <label class="form-check-label" for="exec3">Apply stop losses consistently</label>
                                </div>
                                <div class="form-check">
                                    <input class="form-check-input" type="checkbox" id="exec4">
                                    <label class="form-check-label" for="exec4">Track performance vs expectations</label>
                                </div>
                            </div>
                            <div class="col-md-4">
                                <h5>📈 Optimization Phase</h5>
                                <div class="form-check">
                                    <input class="form-check-input" type="checkbox" id="opt1">
                                    <label class="form-check-label" for="opt1">Review monthly performance</label>
                                </div>
                                <div class="form-check">
                                    <input class="form-check-input" type="checkbox" id="opt2">
                                    <label class="form-check-label" for="opt2">Adjust parameters based on results</label>
                                </div>
                                <div class="form-check">
                                    <input class="form-check-input" type="checkbox" id="opt3">
                                    <label class="form-check-label" for="opt3">Scale successful strategies</label>
                                </div>
                                <div class="form-check">
                                    <input class="form-check-input" type="checkbox" id="opt4">
                                    <label class="form-check-label" for="opt4">Continuous regime monitoring</label>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
        """
        
        return html_content
    
    def run_complete_optimization(self):
        """Run complete optimization analysis."""
        
        print("🚀 Running complete dynamic optimization analysis...")
        
        # Load data
        data = self.load_basis_data()
        if data is None:
            print("❌ No data available for optimization")
            return None
        
        # Normalize and analyze alpha
        normalized_data, scaler = self.normalize_and_analyze_alpha(data)
        
        # Optimize timing
        optimization_results, optimal_params = self.optimize_entry_exit_timing(normalized_data)
        
        # Create charts
        charts = self.create_optimization_charts(normalized_data, optimization_results, optimal_params)
        
        # Generate HTML tab
        html_tab = self.generate_optimization_tab_html(normalized_data, optimization_results, optimal_params, charts)
        
        # Save results
        results_path = self.output_dir / "optimization_results.json"
        if optimal_params is not None:
            with open(results_path, 'w') as f:
                json.dump(optimal_params.to_dict(), f, indent=2, default=str)
        
        tab_path = self.output_dir / "optimization_tab.html"
        with open(tab_path, 'w', encoding='utf-8') as f:
            f.write(html_tab)
        
        print(f"\n🎉 Optimization analysis complete!")
        print(f"📁 Results saved to: {results_path}")
        print(f"🌐 HTML tab saved to: {tab_path}")
        
        return {
            'data': normalized_data,
            'optimization_results': optimization_results,
            'optimal_params': optimal_params,
            'charts': charts,
            'html_tab': html_tab
        }

def main():
    """Main execution."""
    
    print("🎯 DYNAMIC CASH-CARRY OPTIMIZATION")
    print("📊 Advanced timing optimization for maximum alpha")
    print("⚡ Short-term dynamic strategy development")
    
    optimizer = DynamicCashCarryOptimizer()
    results = optimizer.run_complete_optimization()
    
    if results:
        print("\n" + "="*70)
        print("✅ DYNAMIC OPTIMIZATION COMPLETE!")
        print("="*70)
        print("🎯 Key Results:")
        if results['optimal_params'] is not None:
            print(f"   • Optimal Entry APR: {results['optimal_params']['entry_apr']:.1f}%")
            print(f"   • Optimal Exit Multiplier: {results['optimal_params']['exit_multiplier']:.1f}x")
            print(f"   • Optimal Min Hold: {results['optimal_params']['min_hold_days']:.0f} days")
            print(f"   • Expected Sharpe Ratio: {results['optimal_params']['sharpe_ratio']:.2f}")
            print(f"   • Expected Win Rate: {results['optimal_params']['win_rate']:.1f}%")
        print(f"📊 Data analyzed: {len(results['data']):,} observations")
        print("✅ Ready for dynamic alpha generation!")
    else:
        print("❌ Optimization failed")

if __name__ == "__main__":
    main()