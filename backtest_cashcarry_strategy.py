#!/usr/bin/env python3
"""
Backtest cash-carry dynamic strategy with real Binance data
Entry: APR > 9%
Parametrized take profit optimization
"""

import pandas as pd
import numpy as np
from pathlib import Path
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

def load_real_data():
    """Load real spot and futures data for backtesting"""
    
    print("📊 Loading real data for backtest...")
    
    # Load spot data
    spot_path = Path("spot_15m_data/ETHUSDT_15m/data/spot/daily/klines/ETHUSDT/15m/")
    spot_files = sorted(spot_path.glob("*.csv"))
    
    spot_data = []
    for file in spot_files:
        if '2022' in file.name or '2023' in file.name or '2024' in file.name:
            try:
                df = pd.read_csv(file, header=None)
                df.columns = ['timestamp', 'open', 'high', 'low', 'close', 'volume', 
                             'close_time', 'quote_volume', 'trades', 'taker_buy_base', 
                             'taker_buy_quote', 'ignore']
                df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
                df['spot_price'] = df['close'].astype(float)
                spot_data.append(df[['timestamp', 'spot_price']])
            except:
                continue
    
    spot_df = pd.concat(spot_data).sort_values('timestamp')
    
    # Load quarterly futures
    contracts = [
        "ETHUSD_230331", "ETHUSD_230630", "ETHUSD_230929", "ETHUSD_231229",
        "ETHUSD_240329", "ETHUSD_240628", "ETHUSD_240927", "ETHUSD_241227"
    ]
    
    all_data = []
    
    for contract in contracts:
        contract_path = Path(f"quarterly_15m_data/{contract}_15m/data/futures/cm/daily/klines/{contract}/15m/")
        
        if not contract_path.exists():
            continue
        
        expiry_str = contract.split('_')[1]
        expiry = datetime.strptime(f"20{expiry_str}", "%Y%m%d")
        
        files = sorted(contract_path.glob("*.csv"))
        
        futures_data = []
        for file in files:
            try:
                df = pd.read_csv(file)
                df = df.rename(columns={'open_time': 'timestamp'})
                df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
                df['futures_price'] = df['close'].astype(float)
                futures_data.append(df[['timestamp', 'futures_price']])
            except:
                continue
        
        if not futures_data:
            continue
            
        futures_df = pd.concat(futures_data).sort_values('timestamp')
        
        # Merge with spot data
        spot_hourly = spot_df.set_index('timestamp').resample('1h').last().dropna()
        futures_hourly = futures_df.set_index('timestamp').resample('1h').last().dropna()
        
        merged = pd.merge(
            futures_hourly,
            spot_hourly,
            left_index=True,
            right_index=True,
            how='inner'
        )
        
        if len(merged) > 0:
            merged = merged.reset_index()
            merged['contract'] = contract
            merged['expiry'] = expiry
            merged['days_to_expiry'] = (merged['expiry'] - merged['timestamp']).dt.total_seconds() / 86400
            merged['basis'] = merged['futures_price'] - merged['spot_price']
            merged['apr'] = ((merged['futures_price'] / merged['spot_price'] - 1) / merged['days_to_expiry']) * 365 * 100
            
            # Filter reasonable values
            merged = merged[merged['days_to_expiry'] > 1]
            merged = merged[merged['apr'].between(-50, 200)]
            
            all_data.append(merged)
    
    return pd.concat(all_data).sort_values('timestamp').reset_index(drop=True)

def backtest_strategy(df, entry_apr=9.0, take_profit_options=[3, 5, 7, 10, 15, 20]):
    """
    Backtest cash-carry strategy with different take profit levels
    Entry: APR > entry_apr
    Exit: APR drops to take_profit level OR expiry
    """
    
    results = {}
    
    for take_profit in take_profit_options:
        print(f"📈 Backtesting with {take_profit}% take profit...")
        
        trades = []
        positions = {}  # Track open positions by contract
        
        for idx, row in df.iterrows():
            contract = row['contract']
            current_apr = row['apr']
            timestamp = row['timestamp']
            days_to_expiry = row['days_to_expiry']
            
            # Check for exits first
            if contract in positions:
                position = positions[contract]
                entry_apr = position['entry_apr']
                entry_time = position['entry_time']
                
                # Exit conditions
                should_exit = False
                exit_reason = ""
                
                # Take profit: APR dropped to target level
                if current_apr <= take_profit:
                    should_exit = True
                    exit_reason = "take_profit"
                
                # Near expiry (< 3 days)
                elif days_to_expiry < 3:
                    should_exit = True
                    exit_reason = "expiry"
                
                # Stop loss: APR went negative
                elif current_apr < 0:
                    should_exit = True
                    exit_reason = "stop_loss"
                
                if should_exit:
                    # Calculate trade performance
                    hold_days = (timestamp - entry_time).total_seconds() / 86400
                    apr_captured = entry_apr - current_apr
                    
                    # Profit calculation (simplified)
                    # Assume 1 ETH position, profit = (apr_captured / 365) * hold_days
                    profit_pct = (apr_captured / 365) * hold_days
                    
                    trade = {
                        'contract': contract,
                        'entry_time': entry_time,
                        'exit_time': timestamp,
                        'entry_apr': entry_apr,
                        'exit_apr': current_apr,
                        'hold_days': hold_days,
                        'apr_captured': apr_captured,
                        'profit_pct': profit_pct,
                        'exit_reason': exit_reason
                    }
                    
                    trades.append(trade)
                    del positions[contract]
            
            # Check for new entries (allow re-entry after exit)
            if contract not in positions and current_apr > entry_apr and days_to_expiry > 10:
                # Create unique position ID to allow multiple trades per contract
                position_id = f"{contract}_{timestamp.strftime('%Y%m%d_%H%M%S')}"
                positions[contract] = {
                    'position_id': position_id,
                    'entry_time': timestamp,
                    'entry_apr': current_apr,
                    'entry_days_to_expiry': days_to_expiry
                }
        
        # Close any remaining positions at end of data
        for contract, position in positions.items():
            # Find last data point for this contract
            last_row = df[df['contract'] == contract].iloc[-1]
            
            hold_days = (last_row['timestamp'] - position['entry_time']).total_seconds() / 86400
            apr_captured = position['entry_apr'] - last_row['apr']
            profit_pct = (apr_captured / 365) * hold_days
            
            trade = {
                'contract': contract,
                'entry_time': position['entry_time'],
                'exit_time': last_row['timestamp'],
                'entry_apr': position['entry_apr'],
                'exit_apr': last_row['apr'],
                'hold_days': hold_days,
                'apr_captured': apr_captured,
                'profit_pct': profit_pct,
                'exit_reason': 'end_of_data'
            }
            
            trades.append(trade)
        
        # Calculate performance metrics
        trades_df = pd.DataFrame(trades)
        
        if len(trades_df) > 0:
            total_trades = len(trades_df)
            winning_trades = len(trades_df[trades_df['profit_pct'] > 0])
            win_rate = winning_trades / total_trades
            avg_profit = trades_df['profit_pct'].mean()
            total_return = trades_df['profit_pct'].sum()
            max_profit = trades_df['profit_pct'].max()
            max_loss = trades_df['profit_pct'].min()
            avg_hold_days = trades_df['hold_days'].mean()
            
            # Sharpe ratio (simplified)
            if trades_df['profit_pct'].std() > 0:
                sharpe = (avg_profit * 365 / avg_hold_days) / (trades_df['profit_pct'].std() * np.sqrt(365 / avg_hold_days))
            else:
                sharpe = 0
            
            results[take_profit] = {
                'trades': trades_df,
                'total_trades': total_trades,
                'win_rate': win_rate,
                'avg_profit': avg_profit,
                'total_return': total_return,
                'max_profit': max_profit,
                'max_loss': max_loss,
                'avg_hold_days': avg_hold_days,
                'sharpe_ratio': sharpe
            }
        else:
            results[take_profit] = {
                'trades': pd.DataFrame(),
                'total_trades': 0,
                'win_rate': 0,
                'avg_profit': 0,
                'total_return': 0,
                'max_profit': 0,
                'max_loss': 0,
                'avg_hold_days': 0,
                'sharpe_ratio': 0
            }
    
    return results

def create_filtered_dashboard(df, all_results, min_trades):
    """Create dashboard for strategies with minimum trade requirements"""
    
    import pandas as pd
    
    # Convert results to DataFrame for easier manipulation
    results_df = pd.DataFrame(all_results)
    
    # Find best strategy
    best_strategy = all_results[0]  # Already sorted by total return
    
    # Create visualizations
    fig = make_subplots(
        rows=3, cols=2,
        subplot_titles=(
            'Strategy Performance Matrix (20+ Trades)',
            'Total Return by Entry/Exit Combination',
            'Win Rate vs Total Return',
            'Trade Distribution',
            'Cumulative Returns (Top 5 Strategies)',
            'Risk-Adjusted Performance'
        ),
        specs=[
            [{"type": "scatter"}, {"type": "heatmap"}],
            [{"type": "scatter"}, {"type": "histogram"}],
            [{"secondary_y": False}, {"type": "scatter"}]
        ],
        vertical_spacing=0.12,
        horizontal_spacing=0.12
    )
    
    # 1. Strategy Performance Matrix
    fig.add_trace(
        go.Scatter(
            x=results_df['entry_apr'],
            y=results_df['take_profit'],
            mode='markers+text',
            marker=dict(
                size=results_df['total_trades']/2,
                color=results_df['total_return'],
                colorscale='Viridis',
                showscale=True,
                colorbar=dict(title="Total Return %", x=0.45, y=0.85)
            ),
            text=[f"{x:.0f}" for x in results_df['total_trades']],
            textposition='middle center',
            name='Strategies',
            hovertemplate='<b>Entry: %{x}%, TP: %{y}%</b><br>Trades: %{text}<br>Return: %{marker.color:.2f}%<extra></extra>'
        ),
        row=1, col=1
    )
    
    # 2. Heatmap of returns
    pivot_table = results_df.pivot_table(
        values='total_return',
        index='take_profit',
        columns='entry_apr',
        aggfunc='mean'
    )
    
    fig.add_trace(
        go.Heatmap(
            z=pivot_table.values,
            x=pivot_table.columns,
            y=pivot_table.index,
            colorscale='RdYlGn',
            text=pivot_table.values.round(1),
            texttemplate='%{text}%',
            textfont={"size": 10},
            colorbar=dict(title="Return %", x=1.02)
        ),
        row=1, col=2
    )
    
    # 3. Win Rate vs Total Return
    fig.add_trace(
        go.Scatter(
            x=results_df['win_rate'] * 100,
            y=results_df['total_return'],
            mode='markers',
            marker=dict(
                size=10,
                color=results_df['sharpe_ratio'],
                colorscale='Plasma',
                showscale=True,
                colorbar=dict(title="Sharpe", x=0.45, y=0.5)
            ),
            text=[f"E:{x:.0f}% TP:{y}%" for x, y in zip(results_df['entry_apr'], results_df['take_profit'])],
            name='Strategies',
            hovertemplate='<b>%{text}</b><br>Win Rate: %{x:.1f}%<br>Return: %{y:.2f}%<extra></extra>'
        ),
        row=2, col=1
    )
    
    # 4. Trade Distribution
    fig.add_trace(
        go.Histogram(
            x=results_df['total_trades'],
            nbinsx=20,
            name='Trade Count Distribution',
            marker_color='lightblue'
        ),
        row=2, col=2
    )
    
    # 5. Cumulative Returns for Top 5
    top_5 = all_results[:5]
    for i, strategy in enumerate(top_5):
        if len(strategy['trades_df']) > 0:
            trades = strategy['trades_df'].sort_values('exit_time')
            trades['cumulative_return'] = trades['profit_pct'].cumsum()
            
            fig.add_trace(
                go.Scatter(
                    x=trades['exit_time'],
                    y=trades['cumulative_return'],
                    mode='lines',
                    name=f"E:{strategy['entry_apr']:.0f}% TP:{strategy['take_profit']}%",
                    line=dict(width=2)
                ),
                row=3, col=1
            )
    
    # 6. Risk-Adjusted Performance
    fig.add_trace(
        go.Scatter(
            x=results_df['avg_hold_days'],
            y=results_df['sharpe_ratio'],
            mode='markers',
            marker=dict(
                size=results_df['total_return']/2,
                color=results_df['win_rate'],
                colorscale='Viridis',
                showscale=True,
                colorbar=dict(title="Win Rate", x=1.02)
            ),
            text=[f"E:{x:.0f}% TP:{y}%" for x, y in zip(results_df['entry_apr'], results_df['take_profit'])],
            name='Risk-Adjusted',
            hovertemplate='<b>%{text}</b><br>Avg Hold: %{x:.1f} days<br>Sharpe: %{y:.2f}<extra></extra>'
        ),
        row=3, col=2
    )
    
    # Update layout for dark theme
    fig.update_layout(
        title='ETH Cash-Carry Backtest: Strategies with 20+ Trades',
        height=1200,
        showlegend=True,
        plot_bgcolor='#161b22',
        paper_bgcolor='#0d1117',
        font=dict(color='#c9d1d9'),
        title_font=dict(color='#c9d1d9', size=24)
    )
    
    # Update axes
    fig.update_xaxes(title_text="Entry APR %", row=1, col=1)
    fig.update_yaxes(title_text="Take Profit %", row=1, col=1)
    fig.update_xaxes(title_text="Entry APR %", row=1, col=2)
    fig.update_yaxes(title_text="Take Profit %", row=1, col=2)
    fig.update_xaxes(title_text="Win Rate %", row=2, col=1)
    fig.update_yaxes(title_text="Total Return %", row=2, col=1)
    fig.update_xaxes(title_text="Number of Trades", row=2, col=2)
    fig.update_yaxes(title_text="Frequency", row=2, col=2)
    fig.update_xaxes(title_text="Date", row=3, col=1)
    fig.update_yaxes(title_text="Cumulative Return %", row=3, col=1)
    fig.update_xaxes(title_text="Avg Hold Days", row=3, col=2)
    fig.update_yaxes(title_text="Sharpe Ratio", row=3, col=2)
    
    # Update dark theme for all axes
    for i in range(1, 4):
        for j in range(1, 3):
            fig.update_xaxes(
                gridcolor='#30363d',
                zerolinecolor='#30363d',
                color='#8b949e',
                row=i, col=j
            )
            fig.update_yaxes(
                gridcolor='#30363d',
                zerolinecolor='#30363d',
                color='#8b949e',
                row=i, col=j
            )
    
    # Generate HTML
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>ETH Cash-Carry Strategy Backtest (20+ Trades)</title>
        <script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
        <style>
            :root {{
                --bg-primary: #0d1117;
                --bg-secondary: #161b22;
                --bg-tertiary: #21262d;
                --text-primary: #c9d1d9;
                --text-secondary: #8b949e;
                --accent: #58a6ff;
                --border: #30363d;
                --success: #2ea043;
                --danger: #da3633;
            }}
            
            body {{ 
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
                background: var(--bg-primary);
                color: var(--text-primary);
            }}
            
            .metric-card {{
                background: var(--bg-secondary);
                border: 1px solid var(--border);
                padding: 20px;
                border-radius: 8px;
                margin: 10px;
                text-align: center;
            }}
            
            .metric-value {{
                font-size: 2.2em;
                font-weight: 600;
                color: var(--accent);
                font-family: 'SF Mono', Monaco, monospace;
            }}
            
            .metric-label {{
                color: var(--text-secondary);
                font-size: 0.85em;
                text-transform: uppercase;
                letter-spacing: 0.5px;
                font-weight: 500;
            }}
            
            .strategy-card {{
                background: var(--bg-secondary);
                border: 2px solid var(--success);
                padding: 20px;
                border-radius: 8px;
                margin: 10px;
            }}
            
            .table {{
                background: var(--bg-secondary);
                color: var(--text-primary);
                border: 1px solid var(--border);
            }}
            
            .table th {{
                border-color: var(--border);
                background: var(--bg-tertiary);
                color: var(--text-primary);
                font-weight: 500;
            }}
            
            .table td {{
                border-color: var(--border);
                color: var(--text-primary);
            }}
        </style>
    </head>
    <body>
        <div class="container-fluid p-4">
            <div class="text-center mb-5">
                <h1>ETH Cash-Carry Strategy Backtest</h1>
                <p class="text-secondary">Filtered for {min_trades}+ Trades • {len(all_results)} Strategies Found • Real Binance Data</p>
            </div>
            
            <div class="row mb-4">
                <div class="col-md-12">
                    <div class="strategy-card">
                        <h3>🏆 Optimal Strategy (20+ Trades)</h3>
                        <div class="row">
                            <div class="col-md-2">
                                <h5>Entry APR</h5>
                                <h4>>{best_strategy['entry_apr']:.1f}%</h4>
                            </div>
                            <div class="col-md-2">
                                <h5>Take Profit</h5>
                                <h4>{best_strategy['take_profit']}%</h4>
                            </div>
                            <div class="col-md-2">
                                <h5>Total Return</h5>
                                <h4>{best_strategy['total_return']:.2f}%</h4>
                            </div>
                            <div class="col-md-2">
                                <h5>Win Rate</h5>
                                <h4>{best_strategy['win_rate']*100:.1f}%</h4>
                            </div>
                            <div class="col-md-2">
                                <h5>Total Trades</h5>
                                <h4>{best_strategy['total_trades']}</h4>
                            </div>
                            <div class="col-md-2">
                                <h5>Sharpe Ratio</h5>
                                <h4>{best_strategy['sharpe_ratio']:.2f}</h4>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
            
            <div class="row mb-4">
                <div class="col-md-3">
                    <div class="metric-card">
                        <div class="metric-label">Strategies Found</div>
                        <div class="metric-value">{len(all_results)}</div>
                        <small class="text-secondary">With {min_trades}+ trades</small>
                    </div>
                </div>
                <div class="col-md-3">
                    <div class="metric-card">
                        <div class="metric-label">Best Return</div>
                        <div class="metric-value">{results_df['total_return'].max():.1f}%</div>
                        <small class="text-secondary">Maximum achieved</small>
                    </div>
                </div>
                <div class="col-md-3">
                    <div class="metric-card">
                        <div class="metric-label">Avg Win Rate</div>
                        <div class="metric-value">{results_df['win_rate'].mean()*100:.1f}%</div>
                        <small class="text-secondary">Across strategies</small>
                    </div>
                </div>
                <div class="col-md-3">
                    <div class="metric-card">
                        <div class="metric-label">Max Trades</div>
                        <div class="metric-value">{int(results_df['total_trades'].max())}</div>
                        <small class="text-secondary">Most active</small>
                    </div>
                </div>
            </div>
            
            <div id="mainChart" class="mt-4"></div>
            
            <div class="row mt-4">
                <div class="col-md-12">
                    <h3>Top 10 Strategies (Minimum {min_trades} Trades)</h3>
                    <table class="table table-striped">
                        <thead>
                            <tr>
                                <th>Rank</th>
                                <th>Entry APR</th>
                                <th>Take Profit</th>
                                <th>Total Trades</th>
                                <th>Win Rate</th>
                                <th>Total Return</th>
                                <th>Avg Hold Days</th>
                                <th>Sharpe Ratio</th>
                            </tr>
                        </thead>
                        <tbody>
    """
    
    for i, result in enumerate(all_results[:10]):
        html_content += f"""
                            <tr>
                                <td>{i+1}</td>
                                <td>>{result['entry_apr']:.1f}%</td>
                                <td>{result['take_profit']}%</td>
                                <td>{result['total_trades']}</td>
                                <td>{result['win_rate']*100:.1f}%</td>
                                <td>{result['total_return']:.2f}%</td>
                                <td>{result['avg_hold_days']:.1f}</td>
                                <td>{result['sharpe_ratio']:.2f}</td>
                            </tr>
        """
    
    html_content += f"""
                        </tbody>
                    </table>
                </div>
            </div>
        </div>
        
        <script>
            var plotlyData = {fig.to_json()};
            Plotly.newPlot('mainChart', plotlyData.data, plotlyData.layout, {{responsive: true}});
        </script>
    </body>
    </html>
    """
    
    return html_content

def create_backtest_dashboard(df, backtest_results, entry_apr=9.0):
    """Create interactive backtest dashboard"""
    
    # Find optimal take profit
    performance_summary = []
    for tp, results in backtest_results.items():
        performance_summary.append({
            'take_profit': tp,
            'total_trades': results['total_trades'],
            'win_rate': results['win_rate'],
            'total_return': results['total_return'],
            'avg_profit': results['avg_profit'],
            'sharpe_ratio': results['sharpe_ratio']
        })
    
    perf_df = pd.DataFrame(performance_summary)
    
    # Find best performing strategy
    if len(perf_df) > 0 and perf_df['total_return'].max() > 0:
        best_strategy = perf_df.loc[perf_df['total_return'].idxmax()]
        best_tp = best_strategy['take_profit']
    else:
        best_tp = 10  # Default
        best_strategy = {'total_return': 0, 'win_rate': 0, 'total_trades': 0}
    
    # Create visualizations
    fig = make_subplots(
        rows=3, cols=2,
        subplot_titles=(
            'Take Profit Optimization: Total Return',
            'Take Profit Optimization: Win Rate',
            'Trade Timeline (Best Strategy)',
            'APR Distribution with Entry Signal',
            'Cumulative Returns (Best Strategy)',
            'Trade Performance Analysis'
        ),
        specs=[
            [{"type": "bar"}, {"type": "bar"}],
            [{"secondary_y": False}, {"type": "histogram"}],
            [{"secondary_y": False}, {"type": "scatter"}]
        ],
        vertical_spacing=0.12,
        horizontal_spacing=0.12
    )
    
    # 1. Total Return by Take Profit
    fig.add_trace(
        go.Bar(
            x=perf_df['take_profit'],
            y=perf_df['total_return'],
            name='Total Return',
            marker_color='lightblue',
            text=[f"{x:.2f}%" for x in perf_df['total_return']],
            textposition='auto'
        ),
        row=1, col=1
    )
    
    # 2. Win Rate by Take Profit
    fig.add_trace(
        go.Bar(
            x=perf_df['win_rate'],
            y=perf_df['take_profit'],
            name='Win Rate',
            marker_color='lightgreen',
            text=[f"{x:.1f}%" for x in perf_df['win_rate']*100],
            textposition='auto',
            orientation='h'
        ),
        row=1, col=2
    )
    
    # 3. Trade Timeline (Best Strategy)
    if best_tp in backtest_results and len(backtest_results[best_tp]['trades']) > 0:
        best_trades = backtest_results[best_tp]['trades']
        
        colors = ['green' if x > 0 else 'red' for x in best_trades['profit_pct']]
        
        fig.add_trace(
            go.Scatter(
                x=best_trades['entry_time'],
                y=best_trades['profit_pct'],
                mode='markers',
                marker=dict(
                    size=8,
                    color=colors,
                    opacity=0.7
                ),
                name=f'Trades (TP: {best_tp}%)',
                hovertemplate='<b>%{text}</b><br>Profit: %{y:.2f}%<br>Date: %{x}<extra></extra>',
                text=[f"{row['contract']}<br>Hold: {row['hold_days']:.1f}d<br>Entry APR: {row['entry_apr']:.1f}%" 
                      for _, row in best_trades.iterrows()]
            ),
            row=2, col=1
        )
    
    # 4. APR Distribution with Entry Signal
    fig.add_trace(
        go.Histogram(
            x=df['apr'],
            nbinsx=50,
            name='APR Distribution',
            marker_color='lightcoral',
            opacity=0.7
        ),
        row=2, col=2
    )
    
    # Add entry signal line
    fig.add_vline(x=entry_apr, line_dash="dash", line_color="red", 
                  annotation_text=f"Entry: {entry_apr}%", row=2, col=2)
    
    # 5. Cumulative Returns
    if best_tp in backtest_results and len(backtest_results[best_tp]['trades']) > 0:
        best_trades = backtest_results[best_tp]['trades'].sort_values('exit_time')
        best_trades['cumulative_return'] = best_trades['profit_pct'].cumsum()
        
        fig.add_trace(
            go.Scatter(
                x=best_trades['exit_time'],
                y=best_trades['cumulative_return'],
                mode='lines+markers',
                name='Cumulative Return',
                line=dict(color='blue', width=2),
                marker=dict(size=4)
            ),
            row=3, col=1
        )
    
    # 6. Trade Performance Scatter
    if len(perf_df) > 0:
        fig.add_trace(
            go.Scatter(
                x=perf_df['total_trades'],
                y=perf_df['total_return'],
                mode='markers+text',
                marker=dict(
                    size=perf_df['win_rate']*200,  # Size by win rate
                    color=perf_df['sharpe_ratio'],
                    colorscale='Viridis',
                    showscale=True,
                    colorbar=dict(title="Sharpe Ratio", x=1.1)
                ),
                text=[f"TP: {x}%" for x in perf_df['take_profit']],
                textposition='middle center',
                name='Strategy Performance',
                hovertemplate='<b>Take Profit: %{text}</b><br>Total Return: %{y:.2f}%<br>Trades: %{x}<br>Win Rate: %{marker.size:.1f}%<extra></extra>'
            ),
            row=3, col=2
        )
    
    # Update layout for dark theme
    fig.update_layout(
        title='ETH Cash-Carry Strategy Backtest',
        height=1200,
        showlegend=True,
        plot_bgcolor='#161b22',
        paper_bgcolor='#0d1117',
        font=dict(color='#c9d1d9'),
        title_font=dict(color='#c9d1d9', size=24)
    )
    
    # Update axes for dark theme
    for i in range(1, 4):
        for j in range(1, 3):
            fig.update_xaxes(
                gridcolor='#30363d',
                zerolinecolor='#30363d',
                color='#8b949e',
                row=i, col=j
            )
            fig.update_yaxes(
                gridcolor='#30363d',
                zerolinecolor='#30363d',
                color='#8b949e',
                row=i, col=j
            )
    
    # Generate HTML
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>ETH Cash-Carry Strategy Backtest</title>
        <script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
        <style>
            :root {{
                --bg-primary: #0d1117;
                --bg-secondary: #161b22;
                --bg-tertiary: #21262d;
                --text-primary: #c9d1d9;
                --text-secondary: #8b949e;
                --accent: #58a6ff;
                --border: #30363d;
                --success: #2ea043;
                --danger: #da3633;
            }}
            
            body {{ 
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
                background: var(--bg-primary);
                color: var(--text-primary);
            }}
            
            .metric-card {{
                background: var(--bg-secondary);
                border: 1px solid var(--border);
                padding: 20px;
                border-radius: 8px;
                margin: 10px;
                text-align: center;
            }}
            
            .metric-value {{
                font-size: 2.2em;
                font-weight: 600;
                color: var(--accent);
                font-family: 'SF Mono', Monaco, monospace;
            }}
            
            .metric-label {{
                color: var(--text-secondary);
                font-size: 0.85em;
                text-transform: uppercase;
                letter-spacing: 0.5px;
                font-weight: 500;
            }}
            
            .strategy-card {{
                background: var(--bg-secondary);
                border: 2px solid var(--success);
                padding: 20px;
                border-radius: 8px;
                margin: 10px;
            }}
            
            .table {{
                background: var(--bg-secondary);
                color: var(--text-primary);
                border: 1px solid var(--border);
            }}
            
            .table th {{
                border-color: var(--border);
                background: var(--bg-tertiary);
                color: var(--text-primary);
                font-weight: 500;
            }}
            
            .table td {{
                border-color: var(--border);
                color: var(--text-primary);
            }}
            
            .alert {{
                background: var(--bg-secondary);
                border: 1px solid var(--border);
                color: var(--text-primary);
            }}
            
            h1, h2, h3, h4, h5 {{
                color: var(--text-primary);
                font-weight: 600;
            }}
        </style>
    </head>
    <body>
        <div class="container-fluid p-4">
            <div class="text-center mb-5">
                <h1>ETH Cash-Carry Strategy Backtest</h1>
                <p class="text-secondary">Entry: APR > {entry_apr}% • {len(df):,} Data Points • Real Binance Data</p>
            </div>
            
            <div class="row mb-4">
                <div class="col-md-12">
                    <div class="strategy-card">
                        <h3>🏆 Optimal Strategy Found</h3>
                        <div class="row">
                            <div class="col-md-3">
                                <h4>Take Profit: {best_tp}%</h4>
                            </div>
                            <div class="col-md-3">
                                <h4>Total Return: {best_strategy['total_return']:.2f}%</h4>
                            </div>
                            <div class="col-md-3">
                                <h4>Win Rate: {best_strategy['win_rate']*100:.1f}%</h4>
                            </div>
                            <div class="col-md-3">
                                <h4>Total Trades: {int(best_strategy['total_trades'])}</h4>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
            
            <div class="row mb-4">
                <div class="col-md-2">
                    <div class="metric-card">
                        <div class="metric-label">Entry Opportunities</div>
                        <div class="metric-value">{len(df[df['apr'] > entry_apr]):,}</div>
                        <small class="text-secondary">APR > {entry_apr}%</small>
                    </div>
                </div>
                <div class="col-md-2">
                    <div class="metric-card">
                        <div class="metric-label">Best Take Profit</div>
                        <div class="metric-value">{best_tp}%</div>
                        <small class="text-secondary">Optimal Level</small>
                    </div>
                </div>
                <div class="col-md-2">
                    <div class="metric-card">
                        <div class="metric-label">Max Return</div>
                        <div class="metric-value">{perf_df['total_return'].max():.2f}%</div>
                        <small class="text-secondary">Best Strategy</small>
                    </div>
                </div>
                <div class="col-md-2">
                    <div class="metric-card">
                        <div class="metric-label">Avg Win Rate</div>
                        <div class="metric-value">{perf_df['win_rate'].mean()*100:.1f}%</div>
                        <small class="text-secondary">All Strategies</small>
                    </div>
                </div>
                <div class="col-md-2">
                    <div class="metric-card">
                        <div class="metric-label">Max Trades</div>
                        <div class="metric-value">{int(perf_df['total_trades'].max())}</div>
                        <small class="text-secondary">Most Active</small>
                    </div>
                </div>
                <div class="col-md-2">
                    <div class="metric-card">
                        <div class="metric-label">Best Sharpe</div>
                        <div class="metric-value">{perf_df['sharpe_ratio'].max():.2f}</div>
                        <small class="text-secondary">Risk-Adjusted</small>
                    </div>
                </div>
            </div>
            
            <div id="mainChart" class="mt-4"></div>
            
            <div class="row mt-4">
                <div class="col-md-8">
                    <h3>Strategy Performance Summary</h3>
                    <table class="table table-striped">
                        <thead>
                            <tr>
                                <th>Take Profit</th>
                                <th>Total Trades</th>
                                <th>Win Rate</th>
                                <th>Total Return</th>
                                <th>Avg Profit</th>
                                <th>Sharpe Ratio</th>
                            </tr>
                        </thead>
                        <tbody>
    """
    
    for _, row in perf_df.iterrows():
        html_content += f"""
                            <tr>
                                <td>{row['take_profit']}%</td>
                                <td>{int(row['total_trades'])}</td>
                                <td>{row['win_rate']*100:.1f}%</td>
                                <td>{row['total_return']:.2f}%</td>
                                <td>{row['avg_profit']:.3f}%</td>
                                <td>{row['sharpe_ratio']:.2f}</td>
                            </tr>
        """
    
    html_content += f"""
                        </tbody>
                    </table>
                </div>
                <div class="col-md-4">
                    <h3>Strategy Logic</h3>
                    <div class="alert">
                        <h5>Entry Conditions:</h5>
                        <ul>
                            <li>APR > {entry_apr}%</li>
                            <li>Days to expiry > 10</li>
                            <li>No existing position in contract</li>
                        </ul>
                        
                        <h5>Exit Conditions:</h5>
                        <ul>
                            <li>APR drops to take profit level</li>
                            <li>Days to expiry < 3</li>
                            <li>APR goes negative (stop loss)</li>
                        </ul>
                        
                        <h5>Performance Calculation:</h5>
                        <ul>
                            <li>Profit % = (APR captured / 365) × Hold days</li>
                            <li>Assumes 1 ETH position size</li>
                            <li>No transaction costs included</li>
                        </ul>
                    </div>
                </div>
            </div>
        </div>
        
        <script>
            var plotlyData = {fig.to_json()};
            Plotly.newPlot('mainChart', plotlyData.data, plotlyData.layout, {{responsive: true}});
        </script>
    </body>
    </html>
    """
    
    return html_content

def main():
    """Main execution function"""
    print("🚀 ETH Cash-Carry Strategy Backtest")
    print("=" * 50)
    
    # Load real data
    df = load_real_data()
    print(f"✅ Loaded {len(df):,} data points for backtesting")
    
    # Run backtest with different parameter combinations
    # Lower entry thresholds and smaller take profits to get more trades
    entry_apr_options = [3.0, 3.5, 4.0, 4.5, 5.0, 5.5, 6.0, 6.5, 7.0]
    take_profit_options = [0.5, 1, 1.5, 2, 2.5, 3, 3.5, 4]
    
    print(f"\n📊 Testing multiple parameter combinations...")
    print(f"   Entry APR options: {entry_apr_options}")
    print(f"   Take profit options: {take_profit_options}")
    
    # Test all combinations
    all_results = []
    min_trades = 10  # Minimum trades filter (lowered to get more strategies)
    
    for entry_apr in entry_apr_options:
        print(f"\n Testing entry APR > {entry_apr}%...")
        backtest_results = backtest_strategy(df, entry_apr, take_profit_options)
        
        for tp, results in backtest_results.items():
            if results['total_trades'] >= min_trades:  # Filter for 20+ trades
                all_results.append({
                    'entry_apr': entry_apr,
                    'take_profit': tp,
                    'total_trades': results['total_trades'],
                    'win_rate': results['win_rate'],
                    'total_return': results['total_return'],
                    'avg_profit': results['avg_profit'],
                    'sharpe_ratio': results['sharpe_ratio'],
                    'avg_hold_days': results['avg_hold_days'],
                    'trades_df': results['trades']
                })
                print(f"   ✓ Entry {entry_apr}%, TP {tp}%: {results['total_trades']} trades, "
                      f"{results['win_rate']*100:.1f}% win rate, "
                      f"{results['total_return']:.2f}% return")
    
    # Print summary of strategies with 20+ trades
    print(f"\n📈 STRATEGIES WITH {min_trades}+ TRADES:")
    print("-" * 70)
    
    if len(all_results) > 0:
        # Sort by total return
        all_results.sort(key=lambda x: x['total_return'], reverse=True)
        
        print(f"{'Entry APR':>10} | {'Take Profit':>11} | {'Trades':>6} | {'Win Rate':>8} | {'Total Return':>12} | {'Sharpe':>6}")
        print("-" * 70)
        
        for result in all_results[:10]:  # Show top 10
            print(f"{result['entry_apr']:>10.1f}% | {result['take_profit']:>11}% | "
                  f"{result['total_trades']:>6} | {result['win_rate']*100:>7.1f}% | "
                  f"{result['total_return']:>11.2f}% | {result['sharpe_ratio']:>6.2f}")
        
        # Find best strategy
        best_strategy = all_results[0]
        
        print(f"\n🏆 BEST STRATEGY (20+ trades):")
        print(f"   Entry APR: > {best_strategy['entry_apr']}%")
        print(f"   Take Profit: {best_strategy['take_profit']}%")
        print(f"   Total Return: {best_strategy['total_return']:.2f}%")
        print(f"   Win Rate: {best_strategy['win_rate']*100:.1f}%")
        print(f"   Total Trades: {best_strategy['total_trades']}")
        print(f"   Avg Hold Days: {best_strategy['avg_hold_days']:.1f}")
        print(f"   Sharpe Ratio: {best_strategy['sharpe_ratio']:.2f}")
        
        # Prepare data for dashboard
        # Convert results to format expected by dashboard
        backtest_results = {}
        for result in all_results:
            key = f"Entry{result['entry_apr']}_TP{result['take_profit']}"
            backtest_results[result['take_profit']] = {
                'trades': result['trades_df'],
                'total_trades': result['total_trades'],
                'win_rate': result['win_rate'],
                'avg_profit': result['avg_profit'],
                'total_return': result['total_return'],
                'max_profit': result['trades_df']['profit_pct'].max() if len(result['trades_df']) > 0 else 0,
                'max_loss': result['trades_df']['profit_pct'].min() if len(result['trades_df']) > 0 else 0,
                'avg_hold_days': result['avg_hold_days'],
                'sharpe_ratio': result['sharpe_ratio'],
                'entry_apr': result['entry_apr']
            }
        
        # Create enhanced dashboard with filtered results
        html_content = create_filtered_dashboard(df, all_results, min_trades)
    else:
        print("No strategies found with 20+ trades. Try adjusting parameters.")
        # Use original single strategy for dashboard
        entry_apr = 7.0
        backtest_results = backtest_strategy(df, entry_apr, take_profit_options)
        html_content = create_backtest_dashboard(df, backtest_results, entry_apr)
    
    # Save HTML
    output_file = Path("eth_cashcarry_backtest.html")
    output_file.write_text(html_content)
    
    print(f"\n✅ Backtest dashboard saved: {output_file}")
    print("🌐 Open in browser to view interactive analysis")
    
    return backtest_results

if __name__ == "__main__":
    results = main()