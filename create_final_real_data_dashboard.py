#!/usr/bin/env python3
"""
Create final dashboard with ONLY REAL DATA - no mocking, no simulation
"""

import pandas as pd
import numpy as np
from pathlib import Path
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

def load_real_data():
    """Load REAL spot and futures data"""
    
    print("📊 Loading REAL Binance data...")
    
    # Load REAL spot data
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
    print(f"✅ Loaded {len(spot_df):,} REAL spot records")
    
    # Load REAL quarterly futures
    contracts = [
        "ETHUSD_230331", "ETHUSD_230630", "ETHUSD_230929", "ETHUSD_231229",
        "ETHUSD_240329", "ETHUSD_240628", "ETHUSD_240927", "ETHUSD_241227"
    ]
    
    all_real_data = []
    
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
        
        # Resample to hourly
        spot_hourly = spot_df.set_index('timestamp').resample('1h').last().dropna()
        futures_hourly = futures_df.set_index('timestamp').resample('1h').last().dropna()
        
        # Merge REAL data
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
            merged['basis_pct'] = (merged['basis'] / merged['spot_price']) * 100
            merged['apr'] = ((merged['futures_price'] / merged['spot_price'] - 1) / merged['days_to_expiry']) * 365 * 100
            
            # Filter reasonable values
            merged = merged[merged['days_to_expiry'] > 1]
            merged = merged[merged['apr'].between(-50, 200)]
            
            all_real_data.append(merged)
            print(f"✅ {contract}: {len(merged)} REAL calculations")
    
    return pd.concat(all_real_data).sort_values('timestamp')

def create_real_dashboard(df):
    """Create dashboard with ONLY REAL DATA"""
    
    print("\n📊 REAL DATA STATISTICS:")
    print(f"   Total REAL calculations: {len(df):,}")
    print(f"   Mean APR (REAL): {df['apr'].mean():.2f}%")
    print(f"   Median APR (REAL): {df['apr'].median():.2f}%")
    print(f"   Max APR (REAL): {df['apr'].max():.2f}%")
    
    # Create comprehensive charts with REAL DATA ONLY
    fig = make_subplots(
        rows=3, cols=2,
        subplot_titles=(
            'REAL ETH Spot vs Quarterly Futures Prices',
            'REAL Historical APR Time Series',
            'REAL Basis Evolution (%)',
            'REAL APR Distribution',
            'REAL APR vs Days to Expiry',
            'REAL 24H Rolling Average APR'
        ),
        specs=[
            [{"secondary_y": False}, {"secondary_y": False}],
            [{"secondary_y": False}, {"type": "histogram"}],
            [{"type": "scatter"}, {"secondary_y": False}]
        ],
        vertical_spacing=0.12,
        horizontal_spacing=0.12
    )
    
    colors = ['#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4', '#FFEAA7', '#DDA0DD', '#98D8C8', '#F4A460']
    
    # 1. REAL Spot vs Futures
    spot_data = df[['timestamp', 'spot_price']].drop_duplicates().sort_values('timestamp')
    fig.add_trace(
        go.Scatter(
            x=spot_data['timestamp'],
            y=spot_data['spot_price'],
            name='ETH Spot (REAL)',
            line=dict(color='#2E86AB', width=2)
        ),
        row=1, col=1
    )
    
    for i, contract in enumerate(sorted(df['contract'].unique())):
        contract_data = df[df['contract'] == contract]
        fig.add_trace(
            go.Scatter(
                x=contract_data['timestamp'],
                y=contract_data['futures_price'],
                name=contract.replace('ETHUSD_', ''),
                line=dict(color=colors[i % len(colors)], width=1.5),
                opacity=0.8
            ),
            row=1, col=1
        )
    
    # 2. REAL Historical APR
    for i, contract in enumerate(sorted(df['contract'].unique())):
        contract_data = df[df['contract'] == contract]
        fig.add_trace(
            go.Scatter(
                x=contract_data['timestamp'],
                y=contract_data['apr'],
                name=contract.replace('ETHUSD_', ''),
                mode='lines',
                line=dict(color=colors[i % len(colors)], width=1.5)
            ),
            row=1, col=2
        )
    
    # Add REAL reference lines
    fig.add_hline(y=0, line_dash="dash", line_color="gray", row=1, col=2)
    fig.add_hline(y=5, line_dash="dash", line_color="green", annotation_text="5%", row=1, col=2)
    fig.add_hline(y=10, line_dash="dash", line_color="orange", annotation_text="10%", row=1, col=2)
    fig.add_hline(y=12, line_dash="dash", line_color="red", annotation_text="12%", row=1, col=2)
    fig.add_hline(y=df['apr'].mean(), line_dash="dot", line_color="blue", 
                  annotation_text=f"Mean: {df['apr'].mean():.1f}%", row=1, col=2)
    
    # 3. REAL Basis Evolution
    for i, contract in enumerate(sorted(df['contract'].unique())):
        contract_data = df[df['contract'] == contract]
        fig.add_trace(
            go.Scatter(
                x=contract_data['timestamp'],
                y=contract_data['basis_pct'],
                name=contract.replace('ETHUSD_', ''),
                mode='lines',
                line=dict(color=colors[i % len(colors)], width=1),
                showlegend=False
            ),
            row=2, col=1
        )
    
    # 4. REAL APR Distribution
    fig.add_trace(
        go.Histogram(
            x=df['apr'],
            nbinsx=50,
            name='APR Distribution',
            marker_color='lightblue',
            showlegend=False
        ),
        row=2, col=2
    )
    
    fig.add_vline(x=df['apr'].median(), line_dash="dash", line_color="red", 
                  annotation_text=f"Median: {df['apr'].median():.1f}%", row=2, col=2)
    
    # 5. REAL APR vs Days to Expiry
    for i, contract in enumerate(sorted(df['contract'].unique())):
        contract_data = df[df['contract'] == contract]
        fig.add_trace(
            go.Scatter(
                x=contract_data['days_to_expiry'],
                y=contract_data['apr'],
                mode='markers',
                marker=dict(size=3, color=colors[i % len(colors)], opacity=0.6),
                name=contract.replace('ETHUSD_', ''),
                showlegend=False
            ),
            row=3, col=1
        )
    
    # 6. REAL Rolling Average
    rolling_apr = df.set_index('timestamp')['apr'].resample('1h').mean().rolling(window=24).mean()
    fig.add_trace(
        go.Scatter(
            x=rolling_apr.index,
            y=rolling_apr.values,
            name='24H Avg (REAL)',
            line=dict(color='#2E86AB', width=2),
            showlegend=False
        ),
        row=3, col=2
    )
    
    # Update layout for dark theme
    fig.update_layout(
        title='ETH Cash-Carry Analysis',
        height=1200,
        showlegend=True,
        hovermode='x unified',
        plot_bgcolor='#161b22',
        paper_bgcolor='#0d1117',
        font=dict(color='#c9d1d9'),
        title_font=dict(color='#c9d1d9', size=24),
        legend=dict(
            bgcolor='rgba(22, 27, 34, 0.8)',
            bordercolor='#30363d',
            font=dict(color='#c9d1d9')
        )
    )
    
    # Update all axes for dark theme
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
    
    # Update axes
    fig.update_xaxes(title_text="Date", row=1, col=1)
    fig.update_yaxes(title_text="Price (USD)", row=1, col=1)
    fig.update_xaxes(title_text="Date", row=1, col=2)
    fig.update_yaxes(title_text="APR (%)", row=1, col=2)
    fig.update_xaxes(title_text="Date", row=2, col=1)
    fig.update_yaxes(title_text="Basis (%)", row=2, col=1)
    fig.update_xaxes(title_text="APR (%)", row=2, col=2)
    fig.update_yaxes(title_text="Frequency", row=2, col=2)
    fig.update_xaxes(title_text="Days to Expiry", row=3, col=1)
    fig.update_yaxes(title_text="APR (%)", row=3, col=1)
    fig.update_xaxes(title_text="Date", row=3, col=2)
    fig.update_yaxes(title_text="24H Avg APR (%)", row=3, col=2)
    
    # Generate HTML with dark minimalistic design
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>ETH Cash-Carry Analysis</title>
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
            
            h1, h2, h3, h4, h5 {{
                color: var(--text-primary);
                font-weight: 600;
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
        </style>
    </head>
    <body>
        <div class="container-fluid p-4">
            <div class="text-center mb-5">
                <h1>ETH Cash-Carry Analysis</h1>
                <p class="text-secondary">Quantitative Analysis • {len(df):,} Calculations • 8 Contracts</p>
            </div>
            
            <div class="row">
                <div class="col-md-2">
                    <div class="metric-card">
                        <div class="metric-label">Mean APR</div>
                        <div class="metric-value">{df['apr'].mean():.2f}%</div>
                        <small class="text-secondary">Historical Average</small>
                    </div>
                </div>
                <div class="col-md-2">
                    <div class="metric-card">
                        <div class="metric-label">Median APR</div>
                        <div class="metric-value">{df['apr'].median():.2f}%</div>
                        <small class="text-secondary">Middle Value</small>
                    </div>
                </div>
                <div class="col-md-2">
                    <div class="metric-card">
                        <div class="metric-label">75th Percentile</div>
                        <div class="metric-value">{df['apr'].quantile(0.75):.2f}%</div>
                        <small class="text-secondary">Top Quartile</small>
                    </div>
                </div>
                <div class="col-md-2">
                    <div class="metric-card">
                        <div class="metric-label">95th Percentile</div>
                        <div class="metric-value">{df['apr'].quantile(0.95):.2f}%</div>
                        <small class="text-secondary">High Opportunities</small>
                    </div>
                </div>
                <div class="col-md-2">
                    <div class="metric-card">
                        <div class="metric-label">>10% Frequency</div>
                        <div class="metric-value">{(df['apr'] > 10).mean()*100:.1f}%</div>
                        <small class="text-secondary">Entry Signal</small>
                    </div>
                </div>
                <div class="col-md-2">
                    <div class="metric-card">
                        <div class="metric-label">>12% Frequency</div>
                        <div class="metric-value">{(df['apr'] > 12).mean()*100:.1f}%</div>
                        <small class="text-secondary">High Yield</small>
                    </div>
                </div>
            </div>
            
            <div id="mainChart" class="mt-5"></div>
            
            <div class="row mt-5">
                <div class="col-md-6">
                    <h3>Statistical Summary</h3>
                    <div class="alert">
                        <ul class="mb-0">
                            <li>Mean APR: <strong>{df['apr'].mean():.2f}%</strong></li>
                            <li>12% APR threshold occurs <strong>{(df['apr'] > 12).mean()*100:.1f}%</strong> of the time</li>
                            <li>10% APR opportunities: <strong>{(df['apr'] > 10).mean()*100:.1f}%</strong> frequency</li>
                            <li>Conservative 5% APR: <strong>{(df['apr'] > 5).mean()*100:.1f}%</strong> frequency</li>
                        </ul>
                    </div>
                </div>
                <div class="col-md-6">
                    <h3>Strategy Framework</h3>
                    <table class="table">
                        <thead>
                            <tr>
                                <th>Strategy</th>
                                <th>Entry APR</th>
                                <th>Frequency</th>
                                <th>Risk</th>
                            </tr>
                        </thead>
                        <tbody>
                            <tr>
                                <td>Conservative</td>
                                <td>≥ 5%</td>
                                <td>{(df['apr'] >= 5).mean()*100:.1f}%</td>
                                <td>Low</td>
                            </tr>
                            <tr>
                                <td>Moderate</td>
                                <td>≥ 8%</td>
                                <td>{(df['apr'] >= 8).mean()*100:.1f}%</td>
                                <td>Medium</td>
                            </tr>
                            <tr>
                                <td>Aggressive</td>
                                <td>≥ 12%</td>
                                <td>{(df['apr'] >= 12).mean()*100:.1f}%</td>
                                <td>High</td>
                            </tr>
                            <tr>
                                <td>Ultra</td>
                                <td>≥ 15%</td>
                                <td>{(df['apr'] >= 15).mean()*100:.1f}%</td>
                                <td>Very High</td>
                            </tr>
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
    
    # Save REAL DATA HTML
    output_file = Path("eth_cashcarry_REAL_DATA_ONLY.html")
    output_file.write_text(html_content)
    print(f"\n✅ REAL DATA Dashboard saved: {output_file}")
    print("🌐 Open in browser to view 100% REAL Binance data analysis")

if __name__ == "__main__":
    real_data = load_real_data()
    if not real_data.empty:
        create_real_dashboard(real_data)
    else:
        print("❌ No data loaded")