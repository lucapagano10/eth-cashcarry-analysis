#!/usr/bin/env python3
"""
ETH Cash-Carry Quantitative Analysis HTML Dashboard
=================================================
Complete alpha-generating analysis with interactive charts and statistics.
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
from scipy import stats as scipy_stats
import warnings
warnings.filterwarnings('ignore')

class ETHQuantAnalysisHTML:
    """Generate comprehensive HTML dashboard for ETH cash-carry analysis."""
    
    def __init__(self):
        self.quarterly_dir = Path("quarterly_15m_data")
        self.spot_dir = Path("spot_15m_data")
        self.output_dir = Path("eth_quant_dashboard")
        self.output_dir.mkdir(exist_ok=True)
        
        print("🎯 ETH QUANTITATIVE ANALYSIS HTML GENERATOR")
        print("📊 Creating comprehensive alpha-generation dashboard")
        
    def load_and_process_data(self):
        """Load and process all ETH data for analysis."""
        
        print("\n📊 Loading ETH data for quantitative analysis...")
        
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
        
        # Load futures contracts
        contracts = ['ETHUSD_230331', 'ETHUSD_230630', 'ETHUSD_230929', 'ETHUSD_231229',
                    'ETHUSD_240329', 'ETHUSD_240628', 'ETHUSD_240927', 'ETHUSD_241227']
        
        futures_data = {}
        basis_results = {}
        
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
            
            futures_data[contract] = futures_df
            
            # Calculate basis and APR
            start_date = max(spot_data['datetime'].min(), futures_df['datetime'].min())
            end_date = min(spot_data['datetime'].max(), futures_df['datetime'].max())
            
            spot_overlap = spot_data[(spot_data['datetime'] >= start_date) & 
                                    (spot_data['datetime'] <= end_date)].copy()
            fut_overlap = futures_df[(futures_df['datetime'] >= start_date) & 
                                    (futures_df['datetime'] <= end_date)].copy()
            
            if len(spot_overlap) == 0 or len(fut_overlap) == 0:
                continue
            
            # Resample to hourly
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
            
            # Calculate metrics
            merged['basis'] = merged['close_futures'] - merged['close_spot']
            merged['basis_pct'] = (merged['basis'] / merged['close_spot']) * 100
            merged['days_to_expiry'] = (merged['expiry'] - merged['datetime']).dt.days
            merged['years_to_expiry'] = merged['days_to_expiry'] / 365.25
            
            merged = merged[(merged['days_to_expiry'] > 0) & (merged['days_to_expiry'] < 400)]
            
            if len(merged) == 0:
                continue
            
            merged['apr'] = ((merged['close_futures'] / merged['close_spot'] - 1) / 
                           merged['years_to_expiry']) * 100
            merged = merged[merged['apr'].abs() < 500]
            
            if len(merged) == 0:
                continue
            
            merged['contract'] = contract
            basis_results[contract] = merged
            
            print(f"✅ {contract}: {len(merged):,} basis points")
        
        return spot_data, futures_data, basis_results
    
    def create_interactive_charts(self, spot_data, futures_data, basis_results):
        """Create comprehensive interactive charts."""
        
        print("\n📊 Creating interactive charts...")
        
        charts = {}
        
        # 1. Spot Price Evolution
        fig_spot = go.Figure()
        fig_spot.add_trace(go.Scatter(
            x=spot_data['datetime'],
            y=spot_data['close'],
            mode='lines',
            name='ETH Spot Price',
            line=dict(color='#1f77b4', width=2),
            hovertemplate='<b>ETH Spot</b><br>Date: %{x}<br>Price: $%{y:,.2f}<extra></extra>'
        ))
        
        fig_spot.update_layout(
            title='ETH Spot Price Evolution',
            xaxis_title='Date',
            yaxis_title='Price (USD)',
            template='plotly_white',
            height=400
        )
        
        charts['spot_evolution'] = fig_spot.to_html(full_html=False, include_plotlyjs='cdn')
        
        # 2. Futures Prices Overlay
        fig_futures = go.Figure()
        
        # Add spot first
        recent_spot = spot_data[spot_data['datetime'] >= spot_data['datetime'].max() - pd.Timedelta(days=180)]
        fig_futures.add_trace(go.Scatter(
            x=recent_spot['datetime'],
            y=recent_spot['close'],
            mode='lines',
            name='ETH Spot',
            line=dict(color='red', width=3),
            hovertemplate='<b>Spot</b><br>Date: %{x}<br>Price: $%{y:,.2f}<extra></extra>'
        ))
        
        # Add futures
        colors = px.colors.qualitative.Set1
        for i, (contract, data) in enumerate(futures_data.items()):
            recent_futures = data[data['datetime'] >= data['datetime'].max() - pd.Timedelta(days=180)]
            if len(recent_futures) > 0:
                fig_futures.add_trace(go.Scatter(
                    x=recent_futures['datetime'],
                    y=recent_futures['close'],
                    mode='lines',
                    name=contract.split('_')[1],
                    line=dict(color=colors[i % len(colors)], width=2),
                    hovertemplate=f'<b>{contract.split("_")[1]}</b><br>Date: %{{x}}<br>Price: $%{{y:,.2f}}<extra></extra>'
                ))
        
        fig_futures.update_layout(
            title='ETH Spot vs Quarterly Futures (Recent 6 Months)',
            xaxis_title='Date',
            yaxis_title='Price (USD)',
            template='plotly_white',
            height=500
        )
        
        charts['futures_overlay'] = fig_futures.to_html(full_html=False, include_plotlyjs='cdn')
        
        # 3. Basis Evolution
        fig_basis = go.Figure()
        
        for i, (contract, data) in enumerate(basis_results.items()):
            fig_basis.add_trace(go.Scatter(
                x=data['datetime'],
                y=data['basis'],
                mode='lines',
                name=contract.split('_')[1],
                line=dict(color=colors[i % len(colors)], width=2),
                hovertemplate=f'<b>{contract.split("_")[1]}</b><br>Date: %{{x}}<br>Basis: $%{{y:,.2f}}<extra></extra>'
            ))
        
        fig_basis.add_hline(y=0, line_dash="dash", line_color="red", annotation_text="Zero Basis")
        
        fig_basis.update_layout(
            title='Basis Evolution (Futures - Spot)',
            xaxis_title='Date',
            yaxis_title='Basis (USD)',
            template='plotly_white',
            height=500
        )
        
        charts['basis_evolution'] = fig_basis.to_html(full_html=False, include_plotlyjs='cdn')
        
        # 4. APR Evolution
        fig_apr = go.Figure()
        
        for i, (contract, data) in enumerate(basis_results.items()):
            fig_apr.add_trace(go.Scatter(
                x=data['datetime'],
                y=data['apr'],
                mode='lines',
                name=contract.split('_')[1],
                line=dict(color=colors[i % len(colors)], width=2),
                hovertemplate=f'<b>{contract.split("_")[1]}</b><br>Date: %{{x}}<br>APR: %{{y:,.2f}}%<extra></extra>'
            ))
        
        # Add reference lines
        fig_apr.add_hline(y=0, line_dash="dash", line_color="red", annotation_text="0% APR")
        fig_apr.add_hline(y=5, line_dash="dash", line_color="green", annotation_text="5% APR")
        fig_apr.add_hline(y=10, line_dash="dash", line_color="orange", annotation_text="10% APR")
        fig_apr.add_hline(y=20, line_dash="dash", line_color="purple", annotation_text="20% APR")
        
        fig_apr.update_layout(
            title='Annualized APR from Cash-Carry Strategy',
            xaxis_title='Date',
            yaxis_title='APR (%)',
            template='plotly_white',
            height=500
        )
        
        charts['apr_evolution'] = fig_apr.to_html(full_html=False, include_plotlyjs='cdn')
        
        # 5. APR Distribution
        all_apr = pd.concat([data['apr'] for data in basis_results.values()])
        
        fig_dist = go.Figure()
        fig_dist.add_trace(go.Histogram(
            x=all_apr,
            nbinsx=50,
            name='APR Distribution',
            marker_color='blue',
            opacity=0.7,
            hovertemplate='APR Range: %{x}%<br>Frequency: %{y}<extra></extra>'
        ))
        
        fig_dist.add_vline(x=all_apr.mean(), line_dash="dash", line_color="red", 
                          annotation_text=f"Mean: {all_apr.mean():.1f}%")
        fig_dist.add_vline(x=all_apr.median(), line_dash="dash", line_color="green",
                          annotation_text=f"Median: {all_apr.median():.1f}%")
        
        fig_dist.update_layout(
            title='Overall APR Distribution',
            xaxis_title='APR (%)',
            yaxis_title='Frequency',
            template='plotly_white',
            height=400
        )
        
        charts['apr_distribution'] = fig_dist.to_html(full_html=False, include_plotlyjs='cdn')
        
        # 6. APR vs Time to Expiry
        fig_scatter = go.Figure()
        
        for i, (contract, data) in enumerate(basis_results.items()):
            fig_scatter.add_trace(go.Scatter(
                x=data['days_to_expiry'],
                y=data['apr'],
                mode='markers',
                name=contract.split('_')[1],
                marker=dict(color=colors[i % len(colors)], size=4),
                hovertemplate=f'<b>{contract.split("_")[1]}</b><br>Days to Expiry: %{{x}}<br>APR: %{{y:,.2f}}%<extra></extra>'
            ))
        
        fig_scatter.update_layout(
            title='APR vs Time to Expiry',
            xaxis_title='Days to Expiry',
            yaxis_title='APR (%)',
            template='plotly_white',
            height=500
        )
        
        charts['apr_vs_expiry'] = fig_scatter.to_html(full_html=False, include_plotlyjs='cdn')
        
        # 7. Rolling APR Analysis
        fig_rolling = go.Figure()
        
        window = 24 * 7  # 7-day rolling
        for i, (contract, data) in enumerate(basis_results.items()):
            rolling_apr = data.set_index('datetime')['apr'].rolling(window=window, min_periods=1).mean()
            
            fig_rolling.add_trace(go.Scatter(
                x=rolling_apr.index,
                y=rolling_apr.values,
                mode='lines',
                name=f'{contract.split("_")[1]} (7D MA)',
                line=dict(color=colors[i % len(colors)], width=3),
                hovertemplate=f'<b>{contract.split("_")[1]} 7D MA</b><br>Date: %{{x}}<br>APR: %{{y:,.2f}}%<extra></extra>'
            ))
        
        fig_rolling.add_hline(y=5, line_dash="dash", line_color="green", annotation_text="5% Target")
        
        fig_rolling.update_layout(
            title='7-Day Rolling Average APR',
            xaxis_title='Date',
            yaxis_title='APR (%)',
            template='plotly_white',
            height=500
        )
        
        charts['rolling_apr'] = fig_rolling.to_html(full_html=False, include_plotlyjs='cdn')
        
        # 8. Profitability Heatmap
        thresholds = [0, 3, 5, 10, 15, 20, 30]
        contracts = list(basis_results.keys())
        profitability_matrix = []
        
        for threshold in thresholds:
            row = []
            for contract in contracts:
                pct = (basis_results[contract]['apr'] > threshold).mean() * 100
                row.append(pct)
            profitability_matrix.append(row)
        
        fig_heatmap = go.Figure(data=go.Heatmap(
            z=profitability_matrix,
            x=[c.split('_')[1] for c in contracts],
            y=[f'>{t}%' for t in thresholds],
            colorscale='RdYlGn',
            text=[[f'{val:.1f}%' for val in row] for row in profitability_matrix],
            texttemplate='%{text}',
            textfont={"size": 12},
            hovertemplate='Contract: %{x}<br>Threshold: %{y}<br>Profitability: %{z:.1f}%<extra></extra>'
        ))
        
        fig_heatmap.update_layout(
            title='Profitability Analysis (% Time Above Threshold)',
            xaxis_title='Contract',
            yaxis_title='APR Threshold',
            template='plotly_white',
            height=400
        )
        
        charts['profitability_heatmap'] = fig_heatmap.to_html(full_html=False, include_plotlyjs='cdn')
        
        return charts
    
    def calculate_alpha_metrics(self, basis_results):
        """Calculate advanced alpha generation metrics."""
        
        print("\n🧮 Calculating alpha metrics...")
        
        all_data = pd.concat(list(basis_results.values()))
        
        metrics = {
            'total_observations': len(all_data),
            'avg_apr': all_data['apr'].mean(),
            'median_apr': all_data['apr'].median(),
            'std_apr': all_data['apr'].std(),
            'sharpe_ratio': all_data['apr'].mean() / all_data['apr'].std(),
            'max_apr': all_data['apr'].max(),
            'min_apr': all_data['apr'].min(),
            'skewness': scipy_stats.skew(all_data['apr']),
            'kurtosis': scipy_stats.kurtosis(all_data['apr']),
            'var_95': np.percentile(all_data['apr'], 5),
            'var_99': np.percentile(all_data['apr'], 1),
            'positive_apr_pct': (all_data['apr'] > 0).mean() * 100,
            'profitable_3pct': (all_data['apr'] > 3).mean() * 100,
            'profitable_5pct': (all_data['apr'] > 5).mean() * 100,
            'profitable_10pct': (all_data['apr'] > 10).mean() * 100,
            'profitable_20pct': (all_data['apr'] > 20).mean() * 100,
            'max_drawdown': all_data['apr'].max() - all_data['apr'].min(),
            'avg_basis': all_data['basis'].mean(),
            'positive_basis_pct': (all_data['basis'] > 0).mean() * 100
        }
        
        # Contract-specific metrics
        contract_metrics = {}
        for contract, data in basis_results.items():
            contract_metrics[contract] = {
                'count': len(data),
                'avg_apr': data['apr'].mean(),
                'median_apr': data['apr'].median(),
                'std_apr': data['apr'].std(),
                'sharpe': data['apr'].mean() / data['apr'].std() if data['apr'].std() > 0 else 0,
                'max_apr': data['apr'].max(),
                'min_apr': data['apr'].min(),
                'profitable_3pct': (data['apr'] > 3).mean() * 100,
                'profitable_10pct': (data['apr'] > 10).mean() * 100,
                'avg_basis': data['basis'].mean(),
                'period_start': data['datetime'].min().strftime('%Y-%m-%d'),
                'period_end': data['datetime'].max().strftime('%Y-%m-%d')
            }
        
        return metrics, contract_metrics
    
    def generate_trading_signals(self, basis_results):
        """Generate trading signals and strategy insights."""
        
        print("\n📈 Generating trading signals...")
        
        signals = []
        
        # Current opportunities (latest data)
        for contract, data in basis_results.items():
            latest = data.iloc[-1]
            
            signal = {
                'contract': contract.split('_')[1],
                'current_apr': latest['apr'],
                'current_basis': latest['basis'],
                'days_to_expiry': latest['days_to_expiry'],
                'latest_date': latest['datetime'].strftime('%Y-%m-%d'),
                'signal_strength': 'STRONG BUY' if latest['apr'] > 10 else 
                                'BUY' if latest['apr'] > 5 else 
                                'NEUTRAL' if latest['apr'] > 0 else 'AVOID'
            }
            signals.append(signal)
        
        # Strategy recommendations
        all_data = pd.concat(list(basis_results.values()))
        
        recommendations = {
            'optimal_entry_apr': 5.0,
            'target_apr': 8.0,
            'stop_loss_apr': 2.0,
            'min_days_to_expiry': 30,
            'max_position_size': 0.25,  # 25% of portfolio per contract
            'expected_win_rate': (all_data['apr'] > 3).mean() * 100,
            'expected_return_annual': all_data['apr'].mean(),
            'risk_free_rate': 4.0,  # Assume 4% risk-free rate
            'excess_return': all_data['apr'].mean() - 4.0,
            'information_ratio': (all_data['apr'].mean() - 4.0) / all_data['apr'].std()
        }
        
        return signals, recommendations
    
    def create_html_dashboard(self, charts, metrics, contract_metrics, signals, recommendations):
        """Create comprehensive HTML dashboard."""
        
        print("\n🌐 Creating HTML dashboard...")
        
        # Generate contract metrics table
        contract_table_rows = ""
        for contract, data in contract_metrics.items():
            contract_name = contract.split('_')[1]
            contract_table_rows += f"""
            <tr>
                <td class="font-weight-bold">{contract_name}</td>
                <td>{data['count']:,}</td>
                <td>{data['period_start']} to {data['period_end']}</td>
                <td class="text-success">{data['avg_apr']:.2f}%</td>
                <td>{data['median_apr']:.2f}%</td>
                <td>{data['sharpe']:.2f}</td>
                <td class="text-info">{data['max_apr']:.1f}%</td>
                <td class="text-primary">{data['profitable_3pct']:.1f}%</td>
                <td class="text-warning">{data['profitable_10pct']:.1f}%</td>
                <td>${data['avg_basis']:.2f}</td>
            </tr>
            """
        
        # Generate signals table
        signals_table_rows = ""
        for signal in signals:
            signal_class = {
                'STRONG BUY': 'table-success',
                'BUY': 'table-info', 
                'NEUTRAL': 'table-warning',
                'AVOID': 'table-danger'
            }.get(signal['signal_strength'], '')
            
            signals_table_rows += f"""
            <tr class="{signal_class}">
                <td class="font-weight-bold">{signal['contract']}</td>
                <td>{signal['current_apr']:.2f}%</td>
                <td>${signal['current_basis']:.2f}</td>
                <td>{signal['days_to_expiry']}</td>
                <td>{signal['latest_date']}</td>
                <td class="font-weight-bold">{signal['signal_strength']}</td>
            </tr>
            """
        
        html_content = f"""
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>ETH Cash-Carry Alpha Strategy - Quantitative Analysis</title>
            <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
            <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" rel="stylesheet">
            <style>
                body {{ background-color: #f8f9fa; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; }}
                .metric-card {{ transition: transform 0.2s; }}
                .metric-card:hover {{ transform: translateY(-5px); }}
                .chart-container {{ background: white; border-radius: 10px; padding: 20px; margin-bottom: 30px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); }}
                .navbar {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); }}
                .hero-section {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 60px 0; }}
                .metric-value {{ font-size: 2rem; font-weight: bold; }}
                .metric-label {{ font-size: 0.9rem; color: #6c757d; }}
                .signal-strong-buy {{ background-color: #d4edda !important; }}
                .signal-buy {{ background-color: #d1ecf1 !important; }}
                .signal-neutral {{ background-color: #fff3cd !important; }}
                .signal-avoid {{ background-color: #f8d7da !important; }}
                .alpha-highlight {{ background: linear-gradient(135deg, #ff9a9e 0%, #fecfef 50%, #fecfef 100%); padding: 20px; border-radius: 10px; }}
            </style>
        </head>
        <body>
            <!-- Navigation -->
            <nav class="navbar navbar-expand-lg navbar-dark">
                <div class="container">
                    <a class="navbar-brand" href="#"><i class="fas fa-chart-line"></i> ETH Cash-Carry Alpha</a>
                    <div class="navbar-nav ms-auto">
                        <a class="nav-link" href="#overview">Overview</a>
                        <a class="nav-link" href="#charts">Charts</a>
                        <a class="nav-link" href="#signals">Signals</a>
                        <a class="nav-link" href="#strategy">Strategy</a>
                    </div>
                </div>
            </nav>

            <!-- Hero Section -->
            <section class="hero-section" id="overview">
                <div class="container text-center">
                    <h1 class="display-4 mb-4"><i class="fas fa-coins"></i> ETH Cash-Carry Alpha Strategy</h1>
                    <p class="lead mb-4">Comprehensive Quantitative Analysis for Systematic Alpha Generation</p>
                    <div class="alpha-highlight">
                        <h3>🎯 Average Annual Return: {metrics['avg_apr']:.2f}%</h3>
                        <h4>📊 Win Rate: {metrics['profitable_3pct']:.1f}% | Sharpe Ratio: {metrics['sharpe_ratio']:.2f}</h4>
                        <p class="mb-0">Based on {metrics['total_observations']:,} real market observations</p>
                    </div>
                </div>
            </section>

            <!-- Key Metrics -->
            <section class="py-5">
                <div class="container">
                    <h2 class="text-center mb-5">📊 Key Performance Metrics</h2>
                    <div class="row">
                        <div class="col-md-3">
                            <div class="card metric-card h-100 text-center">
                                <div class="card-body">
                                    <i class="fas fa-percentage text-success fa-2x mb-3"></i>
                                    <div class="metric-value text-success">{metrics['avg_apr']:.2f}%</div>
                                    <div class="metric-label">Average Annual Return</div>
                                </div>
                            </div>
                        </div>
                        <div class="col-md-3">
                            <div class="card metric-card h-100 text-center">
                                <div class="card-body">
                                    <i class="fas fa-trophy text-warning fa-2x mb-3"></i>
                                    <div class="metric-value text-warning">{metrics['max_apr']:.1f}%</div>
                                    <div class="metric-label">Maximum APR Observed</div>
                                </div>
                            </div>
                        </div>
                        <div class="col-md-3">
                            <div class="card metric-card h-100 text-center">
                                <div class="card-body">
                                    <i class="fas fa-chart-line text-info fa-2x mb-3"></i>
                                    <div class="metric-value text-info">{metrics['sharpe_ratio']:.2f}</div>
                                    <div class="metric-label">Sharpe Ratio</div>
                                </div>
                            </div>
                        </div>
                        <div class="col-md-3">
                            <div class="card metric-card h-100 text-center">
                                <div class="card-body">
                                    <i class="fas fa-bullseye text-primary fa-2x mb-3"></i>
                                    <div class="metric-value text-primary">{metrics['profitable_3pct']:.1f}%</div>
                                    <div class="metric-label">Win Rate (>3% APR)</div>
                                </div>
                            </div>
                        </div>
                    </div>
                    
                    <!-- Additional Metrics Row -->
                    <div class="row mt-4">
                        <div class="col-md-3">
                            <div class="card metric-card h-100 text-center">
                                <div class="card-body">
                                    <i class="fas fa-database text-secondary fa-2x mb-3"></i>
                                    <div class="metric-value text-secondary">{metrics['total_observations']:,}</div>
                                    <div class="metric-label">Total Observations</div>
                                </div>
                            </div>
                        </div>
                        <div class="col-md-3">
                            <div class="card metric-card h-100 text-center">
                                <div class="card-body">
                                    <i class="fas fa-chart-bar text-danger fa-2x mb-3"></i>
                                    <div class="metric-value text-danger">{metrics['std_apr']:.2f}%</div>
                                    <div class="metric-label">APR Volatility</div>
                                </div>
                            </div>
                        </div>
                        <div class="col-md-3">
                            <div class="card metric-card h-100 text-center">
                                <div class="card-body">
                                    <i class="fas fa-star text-purple fa-2x mb-3"></i>
                                    <div class="metric-value text-dark">{recommendations['information_ratio']:.2f}</div>
                                    <div class="metric-label">Information Ratio</div>
                                </div>
                            </div>
                        </div>
                        <div class="col-md-3">
                            <div class="card metric-card h-100 text-center">
                                <div class="card-body">
                                    <i class="fas fa-rocket text-success fa-2x mb-3"></i>
                                    <div class="metric-value text-success">{metrics['profitable_10pct']:.1f}%</div>
                                    <div class="metric-label">High-Yield Opportunities (>10%)</div>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </section>

            <!-- Trading Signals -->
            <section class="py-5 bg-light" id="signals">
                <div class="container">
                    <h2 class="text-center mb-5">🚦 Current Trading Signals</h2>
                    <div class="card">
                        <div class="card-header bg-primary text-white">
                            <h4 class="mb-0">Latest Contract Analysis</h4>
                        </div>
                        <div class="card-body">
                            <div class="table-responsive">
                                <table class="table table-hover">
                                    <thead class="table-dark">
                                        <tr>
                                            <th>Contract</th>
                                            <th>Current APR</th>
                                            <th>Current Basis</th>
                                            <th>Days to Expiry</th>
                                            <th>Latest Date</th>
                                            <th>Signal</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                                        {signals_table_rows}
                                    </tbody>
                                </table>
                            </div>
                        </div>
                    </div>
                </div>
            </section>

            <!-- Interactive Charts -->
            <section class="py-5" id="charts">
                <div class="container">
                    <h2 class="text-center mb-5">📈 Interactive Analysis Charts</h2>
                    
                    <!-- Spot Price Evolution -->
                    <div class="chart-container">
                        <h4><i class="fas fa-line-chart"></i> ETH Spot Price Evolution</h4>
                        {charts['spot_evolution']}
                    </div>
                    
                    <!-- Futures Overlay -->
                    <div class="chart-container">
                        <h4><i class="fas fa-layer-group"></i> Spot vs Quarterly Futures Overlay</h4>
                        {charts['futures_overlay']}
                    </div>
                    
                    <!-- Basis Evolution -->
                    <div class="chart-container">
                        <h4><i class="fas fa-balance-scale"></i> Basis Evolution (Futures - Spot)</h4>
                        {charts['basis_evolution']}
                    </div>
                    
                    <!-- APR Evolution -->
                    <div class="chart-container">
                        <h4><i class="fas fa-percentage"></i> Annualized APR Evolution</h4>
                        {charts['apr_evolution']}
                    </div>
                    
                    <!-- APR Distribution -->
                    <div class="chart-container">
                        <h4><i class="fas fa-chart-bar"></i> APR Distribution Analysis</h4>
                        {charts['apr_distribution']}
                    </div>
                    
                    <!-- APR vs Expiry -->
                    <div class="chart-container">
                        <h4><i class="fas fa-clock"></i> APR vs Time to Expiry</h4>
                        {charts['apr_vs_expiry']}
                    </div>
                    
                    <!-- Rolling APR -->
                    <div class="chart-container">
                        <h4><i class="fas fa-chart-area"></i> 7-Day Rolling Average APR</h4>
                        {charts['rolling_apr']}
                    </div>
                    
                    <!-- Profitability Heatmap -->
                    <div class="chart-container">
                        <h4><i class="fas fa-fire"></i> Profitability Heatmap</h4>
                        {charts['profitability_heatmap']}
                    </div>
                </div>
            </section>

            <!-- Contract Performance Table -->
            <section class="py-5 bg-light">
                <div class="container">
                    <h2 class="text-center mb-5">📋 Detailed Contract Performance</h2>
                    <div class="card">
                        <div class="card-header bg-success text-white">
                            <h4 class="mb-0">Historical Contract Analysis</h4>
                        </div>
                        <div class="card-body">
                            <div class="table-responsive">
                                <table class="table table-striped table-hover">
                                    <thead class="table-dark">
                                        <tr>
                                            <th>Contract</th>
                                            <th>Data Points</th>
                                            <th>Period</th>
                                            <th>Avg APR</th>
                                            <th>Median APR</th>
                                            <th>Sharpe Ratio</th>
                                            <th>Max APR</th>
                                            <th>Win Rate (>3%)</th>
                                            <th>High-Yield (>10%)</th>
                                            <th>Avg Basis</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                                        {contract_table_rows}
                                    </tbody>
                                </table>
                            </div>
                        </div>
                    </div>
                </div>
            </section>

            <!-- Strategy Recommendations -->
            <section class="py-5" id="strategy">
                <div class="container">
                    <h2 class="text-center mb-5">🎯 Alpha Generation Strategy</h2>
                    <div class="row">
                        <div class="col-md-6">
                            <div class="card h-100">
                                <div class="card-header bg-warning text-dark">
                                    <h4 class="mb-0"><i class="fas fa-bullseye"></i> Entry Criteria</h4>
                                </div>
                                <div class="card-body">
                                    <ul class="list-unstyled">
                                        <li><strong>🎯 Target APR:</strong> ≥ {recommendations['optimal_entry_apr']:.0f}%</li>
                                        <li><strong>⏰ Min Time to Expiry:</strong> {recommendations['min_days_to_expiry']} days</li>
                                        <li><strong>📊 Expected Win Rate:</strong> {recommendations['expected_win_rate']:.1f}%</li>
                                        <li><strong>💰 Expected Annual Return:</strong> {recommendations['expected_return_annual']:.2f}%</li>
                                        <li><strong>🛡️ Information Ratio:</strong> {recommendations['information_ratio']:.2f}</li>
                                    </ul>
                                </div>
                            </div>
                        </div>
                        <div class="col-md-6">
                            <div class="card h-100">
                                <div class="card-header bg-danger text-white">
                                    <h4 class="mb-0"><i class="fas fa-shield-alt"></i> Risk Management</h4>
                                </div>
                                <div class="card-body">
                                    <ul class="list-unstyled">
                                        <li><strong>🛑 Stop Loss:</strong> APR < {recommendations['stop_loss_apr']:.0f}%</li>
                                        <li><strong>📏 Max Position Size:</strong> {recommendations['max_position_size']*100:.0f}% per contract</li>
                                        <li><strong>📈 Target APR:</strong> {recommendations['target_apr']:.0f}%</li>
                                        <li><strong>🏦 Risk-Free Rate:</strong> {recommendations['risk_free_rate']:.0f}%</li>
                                        <li><strong>⚡ Excess Return:</strong> {recommendations['excess_return']:.2f}%</li>
                                    </ul>
                                </div>
                            </div>
                        </div>
                    </div>
                    
                    <!-- Implementation Guide -->
                    <div class="row mt-4">
                        <div class="col-12">
                            <div class="card">
                                <div class="card-header bg-info text-white">
                                    <h4 class="mb-0"><i class="fas fa-cogs"></i> Implementation Roadmap</h4>
                                </div>
                                <div class="card-body">
                                    <div class="row">
                                        <div class="col-md-4">
                                            <h5><i class="fas fa-play-circle text-success"></i> Phase 1: Setup</h5>
                                            <ul>
                                                <li>Monitor real-time basis spreads</li>
                                                <li>Set up automated alerts for APR > 5%</li>
                                                <li>Establish position sizing framework</li>
                                            </ul>
                                        </div>
                                        <div class="col-md-4">
                                            <h5><i class="fas fa-rocket text-warning"></i> Phase 2: Execution</h5>
                                            <ul>
                                                <li>Enter positions when criteria met</li>
                                                <li>Monitor basis convergence</li>
                                                <li>Manage risk dynamically</li>
                                            </ul>
                                        </div>
                                        <div class="col-md-4">
                                            <h5><i class="fas fa-chart-line text-info"></i> Phase 3: Optimization</h5>
                                            <ul>
                                                <li>Track performance vs benchmarks</li>
                                                <li>Optimize position sizing</li>
                                                <li>Refine entry/exit criteria</li>
                                            </ul>
                                        </div>
                                    </div>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </section>

            <!-- Footer -->
            <footer class="bg-dark text-white py-4">
                <div class="container text-center">
                    <p class="mb-2"><strong>ETH Cash-Carry Alpha Strategy Dashboard</strong></p>
                    <p class="mb-0">Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | Data Source: Binance Real Market Data</p>
                    <p class="mb-0">⚠️ <em>For informational purposes only. Not financial advice.</em></p>
                </div>
            </footer>

            <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/js/bootstrap.bundle.min.js"></script>
        </body>
        </html>
        """
        
        return html_content
    
    def generate_dashboard(self):
        """Generate complete HTML dashboard."""
        
        print("🚀 Generating ETH Cash-Carry Alpha Dashboard...")
        
        # Load and process data
        spot_data, futures_data, basis_results = self.load_and_process_data()
        
        if len(basis_results) == 0:
            print("❌ No basis results available")
            return None
        
        # Create interactive charts
        charts = self.create_interactive_charts(spot_data, futures_data, basis_results)
        
        # Calculate metrics
        metrics, contract_metrics = self.calculate_alpha_metrics(basis_results)
        
        # Generate trading signals
        signals, recommendations = self.generate_trading_signals(basis_results)
        
        # Create HTML dashboard
        html_content = self.create_html_dashboard(charts, metrics, contract_metrics, signals, recommendations)
        
        # Save dashboard
        dashboard_path = self.output_dir / "eth_cash_carry_alpha_dashboard.html"
        with open(dashboard_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        print(f"\n🎉 Dashboard generated successfully!")
        print(f"📁 Saved to: {dashboard_path.absolute()}")
        print(f"🌐 Open in browser to view complete analysis")
        
        return dashboard_path

def main():
    """Main execution."""
    
    print("🎯 ETH CASH-CARRY ALPHA DASHBOARD GENERATOR")
    print("📊 Creating the ultimate quantitative analysis tool")
    print("🚀 Ready for systematic alpha generation")
    
    generator = ETHQuantAnalysisHTML()
    dashboard_path = generator.generate_dashboard()
    
    if dashboard_path:
        print("\n" + "="*70)
        print("✅ ETH CASH-CARRY ALPHA DASHBOARD COMPLETE!")
        print("="*70)
        print(f"📈 Interactive dashboard: {dashboard_path.name}")
        print("🎯 Features included:")
        print("   • Interactive Plotly charts")
        print("   • Real-time trading signals") 
        print("   • Comprehensive performance metrics")
        print("   • Alpha generation strategy")
        print("   • Risk management framework")
        print("   • Implementation roadmap")
        print("\n🌐 Open the HTML file in your browser for full analysis!")
    else:
        print("❌ Dashboard generation failed")

if __name__ == "__main__":
    main()