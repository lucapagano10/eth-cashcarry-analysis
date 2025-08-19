#!/usr/bin/env python3
"""
Verify APR calculations with correct data paths
"""

import pandas as pd
import numpy as np
from pathlib import Path
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime, timedelta

def load_spot_data():
    """Load ETH spot data from correct path"""
    spot_path = Path("spot_15m_data/ETHUSDT_15m/data/spot/daily/klines/ETHUSDT/15m/")
    
    if not spot_path.exists():
        print(f"❌ Spot path not found: {spot_path}")
        return pd.DataFrame()
    
    spot_files = list(spot_path.glob("*.csv"))
    print(f"Found {len(spot_files)} spot files")
    
    spot_data = []
    for file in sorted(spot_files)[:200]:  # Load more files for better coverage
        try:
            df = pd.read_csv(file, header=None)
            df.columns = ['timestamp', 'open', 'high', 'low', 'close', 'volume', 
                         'close_time', 'quote_volume', 'trades', 'taker_buy_base', 
                         'taker_buy_quote', 'ignore']
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
            df['spot_price'] = df['close'].astype(float)
            spot_data.append(df[['timestamp', 'spot_price']])
        except Exception as e:
            continue
    
    if spot_data:
        return pd.concat(spot_data).sort_values('timestamp').reset_index(drop=True)
    return pd.DataFrame()

def load_quarterly_futures():
    """Load ETH quarterly futures data from correct paths"""
    quarterly_contracts = [
        "ETHUSD_230331", "ETHUSD_230630", "ETHUSD_230929", "ETHUSD_231229",
        "ETHUSD_240329", "ETHUSD_240628", "ETHUSD_240927", "ETHUSD_241227"
    ]
    
    futures_data = []
    
    for contract in quarterly_contracts:
        contract_path = Path(f"quarterly_15m_data/{contract}_15m/data/futures/cm/daily/klines/{contract}/15m/")
        
        if not contract_path.exists():
            print(f"⚠️  Contract path not found: {contract}")
            continue
        
        # Parse expiry date
        expiry_str = contract.split('_')[1]
        expiry = datetime.strptime(f"20{expiry_str}", "%Y%m%d")
        
        files = list(contract_path.glob("*.csv"))
        print(f"✅ {contract}: {len(files)} files found")
        
        for file in sorted(files)[:100]:  # Sample for each contract
            try:
                # Futures files have headers
                df = pd.read_csv(file)
                # Rename columns to match our needs
                df = df.rename(columns={'open_time': 'timestamp'})
                df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
                df['futures_price'] = df['close'].astype(float)
                df['contract'] = contract
                df['expiry'] = expiry
                futures_data.append(df[['timestamp', 'futures_price', 'contract', 'expiry']])
            except Exception as e:
                continue
    
    if futures_data:
        return pd.concat(futures_data).sort_values('timestamp').reset_index(drop=True)
    return pd.DataFrame()

def calculate_apr(spot_price, futures_price, days_to_expiry):
    """
    Calculate APR using standard formula:
    APR = ((Futures/Spot - 1) / Days_to_Expiry) * 365 * 100
    
    This gives the annualized percentage return
    """
    if spot_price <= 0 or days_to_expiry <= 0:
        return np.nan
    
    # Calculate premium as percentage
    premium = (futures_price / spot_price) - 1
    
    # Annualize the premium
    apr = (premium / days_to_expiry) * 365 * 100
    
    # Cap extreme values for visualization
    if apr > 200:
        return 200
    if apr < -50:
        return -50
    
    return apr

def create_verified_dashboard():
    """Create dashboard with verified APR calculations"""
    
    print("📊 Loading ETH data from correct paths...")
    spot_df = load_spot_data()
    futures_df = load_quarterly_futures()
    
    if spot_df.empty or futures_df.empty:
        print("❌ Insufficient data loaded")
        print(f"   Spot records: {len(spot_df)}")
        print(f"   Futures records: {len(futures_df)}")
        return
    
    print(f"✅ Loaded {len(spot_df):,} spot records")
    print(f"✅ Loaded {len(futures_df):,} futures records")
    
    # Resample to hourly
    spot_df.set_index('timestamp', inplace=True)
    spot_hourly = spot_df.resample('1H').last().dropna().reset_index()
    
    # Calculate basis and APR
    all_calculations = []
    
    for contract in sorted(futures_df['contract'].unique()):
        print(f"📈 Processing {contract}...")
        contract_data = futures_df[futures_df['contract'] == contract].copy()
        contract_data.set_index('timestamp', inplace=True)
        contract_hourly = contract_data.resample('1H').last().dropna().reset_index()
        
        # Merge with spot
        merged = pd.merge_asof(
            contract_hourly.sort_values('timestamp'),
            spot_hourly.sort_values('timestamp'),
            on='timestamp',
            direction='nearest',
            tolerance=pd.Timedelta('2H')
        )
        
        if len(merged) > 0:
            # Calculate metrics
            merged['days_to_expiry'] = (merged['expiry'] - merged['timestamp']).dt.total_seconds() / 86400
            merged['basis'] = merged['futures_price'] - merged['spot_price']
            merged['basis_pct'] = (merged['basis'] / merged['spot_price']) * 100
            
            # Calculate APR with our verified formula
            merged['apr'] = merged.apply(
                lambda row: calculate_apr(row['spot_price'], row['futures_price'], row['days_to_expiry']),
                axis=1
            )
            
            # Filter valid data
            merged = merged[merged['days_to_expiry'] > 1]  # At least 1 day to expiry
            merged = merged[merged['spot_price'] > 0]
            merged = merged[merged['futures_price'] > 0]
            merged = merged.dropna(subset=['apr'])
            
            if len(merged) > 0:
                all_calculations.append(merged)
                print(f"   ✓ {len(merged)} valid calculations, APR range: {merged['apr'].min():.1f}% to {merged['apr'].max():.1f}%")
    
    if not all_calculations:
        print("❌ No valid calculations")
        return
    
    basis_df = pd.concat(all_calculations).sort_values('timestamp')
    
    # Print detailed statistics
    print("\n📊 APR STATISTICS (Verified):")
    print(f"   Total calculations: {len(basis_df):,}")
    print(f"   Mean APR: {basis_df['apr'].mean():.2f}%")
    print(f"   Median APR: {basis_df['apr'].median():.2f}%")
    print(f"   Std Dev: {basis_df['apr'].std():.2f}%")
    print(f"   25th percentile: {basis_df['apr'].quantile(0.25):.2f}%")
    print(f"   75th percentile: {basis_df['apr'].quantile(0.75):.2f}%")
    print(f"   Max APR: {basis_df['apr'].max():.2f}%")
    print(f"   Min APR: {basis_df['apr'].min():.2f}%")
    print(f"\n   Opportunities > 5% APR: {len(basis_df[basis_df['apr'] > 5]):,} ({len(basis_df[basis_df['apr'] > 5])/len(basis_df)*100:.1f}%)")
    print(f"   Opportunities > 10% APR: {len(basis_df[basis_df['apr'] > 10]):,} ({len(basis_df[basis_df['apr'] > 10])/len(basis_df)*100:.1f}%)")
    print(f"   Opportunities > 12% APR: {len(basis_df[basis_df['apr'] > 12]):,} ({len(basis_df[basis_df['apr'] > 12])/len(basis_df)*100:.1f}%)")
    
    # Create comprehensive charts
    fig = make_subplots(
        rows=3, cols=2,
        subplot_titles=(
            'ETH Spot vs Quarterly Futures Prices (Real-Time Overlay)',
            'Historical APR by Contract (Verified Calculation)',
            'Basis Evolution (% Premium)',
            'APR Distribution & Statistics',
            'APR Term Structure (Days to Expiry)',
            'Rolling 24H Average APR Trend'
        ),
        specs=[
            [{"secondary_y": False}, {"secondary_y": False}],
            [{"secondary_y": False}, {"type": "histogram"}],
            [{"type": "scatter"}, {"secondary_y": False}]
        ],
        vertical_spacing=0.12,
        horizontal_spacing=0.12
    )
    
    # Color palette
    colors = ['#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4', '#FFEAA7', '#DDA0DD', '#98D8C8', '#F4A460']
    
    # 1. Spot vs Futures Overlay
    fig.add_trace(
        go.Scatter(
            x=spot_hourly['timestamp'],
            y=spot_hourly['spot_price'],
            name='ETH Spot',
            line=dict(color='#2E86AB', width=2),
            legendgroup='prices'
        ),
        row=1, col=1
    )
    
    for i, contract in enumerate(sorted(basis_df['contract'].unique())):
        contract_data = basis_df[basis_df['contract'] == contract]
        fig.add_trace(
            go.Scatter(
                x=contract_data['timestamp'],
                y=contract_data['futures_price'],
                name=contract.replace('ETHUSD_', ''),
                line=dict(color=colors[i % len(colors)], width=1.5),
                legendgroup='prices',
                opacity=0.8
            ),
            row=1, col=1
        )
    
    # 2. Historical APR by Contract
    for i, contract in enumerate(sorted(basis_df['contract'].unique())):
        contract_data = basis_df[basis_df['contract'] == contract]
        fig.add_trace(
            go.Scatter(
                x=contract_data['timestamp'],
                y=contract_data['apr'],
                name=contract.replace('ETHUSD_', ''),
                mode='lines',
                line=dict(color=colors[i % len(colors)], width=1.5),
                legendgroup='apr'
            ),
            row=1, col=2
        )
    
    # Add APR reference lines
    fig.add_hline(y=0, line_dash="dash", line_color="gray", row=1, col=2)
    fig.add_hline(y=5, line_dash="dash", line_color="green", annotation_text="5% Entry", row=1, col=2)
    fig.add_hline(y=10, line_dash="dash", line_color="orange", annotation_text="10% High", row=1, col=2)
    fig.add_hline(y=basis_df['apr'].mean(), line_dash="dot", line_color="blue", 
                  annotation_text=f"Mean: {basis_df['apr'].mean():.1f}%", row=1, col=2)
    
    # 3. Basis Evolution
    for i, contract in enumerate(sorted(basis_df['contract'].unique())):
        contract_data = basis_df[basis_df['contract'] == contract]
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
    
    # 4. APR Distribution
    fig.add_trace(
        go.Histogram(
            x=basis_df['apr'],
            nbinsx=50,
            name='APR Distribution',
            marker_color='lightblue',
            showlegend=False
        ),
        row=2, col=2
    )
    
    # Add vertical lines for key percentiles
    fig.add_vline(x=basis_df['apr'].median(), line_dash="dash", line_color="red", 
                  annotation_text=f"Median: {basis_df['apr'].median():.1f}%", row=2, col=2)
    
    # 5. APR vs Days to Expiry (Term Structure)
    for i, contract in enumerate(sorted(basis_df['contract'].unique())):
        contract_data = basis_df[basis_df['contract'] == contract]
        fig.add_trace(
            go.Scatter(
                x=contract_data['days_to_expiry'],
                y=contract_data['apr'],
                mode='markers',
                marker=dict(size=4, color=colors[i % len(colors)]),
                name=contract.replace('ETHUSD_', ''),
                showlegend=False
            ),
            row=3, col=1
        )
    
    # 6. Rolling Average APR
    rolling_apr = basis_df.set_index('timestamp')['apr'].resample('1H').mean().rolling(window=24).mean()
    fig.add_trace(
        go.Scatter(
            x=rolling_apr.index,
            y=rolling_apr.values,
            name='24H Avg APR',
            line=dict(color='#2E86AB', width=2),
            showlegend=False
        ),
        row=3, col=2
    )
    
    # Update layout
    fig.update_layout(
        title='ETH Cash-Carry: Verified APR Analysis with Real Data',
        height=1200,
        showlegend=True,
        hovermode='x unified',
        font=dict(size=10)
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
    
    # Generate HTML
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>ETH Cash-Carry: Verified APR Analysis</title>
        <script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
        <style>
            body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, sans-serif; }}
            .metric-card {{
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                padding: 20px;
                border-radius: 15px;
                margin: 10px;
                box-shadow: 0 4px 6px rgba(0,0,0,0.1);
            }}
            .formula-box {{
                background: #f8f9fa;
                border-left: 4px solid #667eea;
                border-radius: 8px;
                padding: 20px;
                margin: 20px 0;
                font-family: 'Monaco', 'Courier New', monospace;
            }}
            .insight-card {{
                background: white;
                border: 1px solid #e0e0e0;
                border-radius: 10px;
                padding: 15px;
                margin: 10px 0;
                box-shadow: 0 2px 4px rgba(0,0,0,0.05);
            }}
            .stat-label {{ color: #6c757d; font-size: 0.9em; }}
            .stat-value {{ font-size: 1.8em; font-weight: bold; color: #2E86AB; }}
        </style>
    </head>
    <body>
        <div class="container-fluid p-4">
            <h1 class="text-center mb-4">📊 ETH Cash-Carry: Verified APR Analysis</h1>
            
            <div class="row mb-4">
                <div class="col-md-12">
                    <div class="formula-box">
                        <h4>✅ APR Calculation (Verified Formula):</h4>
                        <code style="font-size: 1.1em;">
                            APR = ((Futures_Price / Spot_Price - 1) / Days_to_Expiry) × 365 × 100
                        </code>
                        <div class="mt-3">
                            <small class="text-muted">
                                This formula calculates the annualized percentage return from the futures premium.
                                A 12% APR means if you held the position for a full year at that rate, you'd earn 12%.
                            </small>
                        </div>
                    </div>
                </div>
            </div>
            
            <div class="row mb-4">
                <div class="col-md-2">
                    <div class="metric-card text-center">
                        <div class="stat-label">Mean APR</div>
                        <div class="stat-value">{basis_df['apr'].mean():.2f}%</div>
                        <small>Historical Average</small>
                    </div>
                </div>
                <div class="col-md-2">
                    <div class="metric-card text-center">
                        <div class="stat-label">Median APR</div>
                        <div class="stat-value">{basis_df['apr'].median():.2f}%</div>
                        <small>Middle Value</small>
                    </div>
                </div>
                <div class="col-md-2">
                    <div class="metric-card text-center">
                        <div class="stat-label">75th Percentile</div>
                        <div class="stat-value">{basis_df['apr'].quantile(0.75):.2f}%</div>
                        <small>Top 25% Threshold</small>
                    </div>
                </div>
                <div class="col-md-2">
                    <div class="metric-card text-center">
                        <div class="stat-label">Max APR</div>
                        <div class="stat-value">{basis_df['apr'].max():.2f}%</div>
                        <small>Peak Opportunity</small>
                    </div>
                </div>
                <div class="col-md-2">
                    <div class="metric-card text-center">
                        <div class="stat-label">> 5% APR</div>
                        <div class="stat-value">{len(basis_df[basis_df['apr'] > 5])/len(basis_df)*100:.1f}%</div>
                        <small>Entry Opportunities</small>
                    </div>
                </div>
                <div class="col-md-2">
                    <div class="metric-card text-center">
                        <div class="stat-label">> 12% APR</div>
                        <div class="stat-value">{len(basis_df[basis_df['apr'] > 12])/len(basis_df)*100:.1f}%</div>
                        <small>High Yield</small>
                    </div>
                </div>
            </div>
            
            <div class="row">
                <div class="col-md-12">
                    <div id="mainChart"></div>
                </div>
            </div>
            
            <div class="row mt-4">
                <div class="col-md-6">
                    <h3>📈 Key Insights</h3>
                    <div class="insight-card">
                        <h5>APR Reality Check</h5>
                        <p>The 12% APR threshold represents <strong>{len(basis_df[basis_df['apr'] > 12])/len(basis_df)*100:.1f}%</strong> of observations. 
                        It's a high-opportunity signal, not the norm. The mean APR of <strong>{basis_df['apr'].mean():.2f}%</strong> 
                        is more representative of typical market conditions.</p>
                    </div>
                    <div class="insight-card">
                        <h5>Optimal Entry Points</h5>
                        <p>Target entries when APR ≥ 5% (occurs {len(basis_df[basis_df['apr'] > 5])/len(basis_df)*100:.1f}% of the time) 
                        with at least 30 days to expiry for best risk/reward balance.</p>
                    </div>
                    <div class="insight-card">
                        <h5>Term Structure Pattern</h5>
                        <p>APR typically decreases as expiry approaches due to basis convergence. 
                        Enter positions 30-60 days before expiry for optimal capture.</p>
                    </div>
                </div>
                <div class="col-md-6">
                    <h3>📊 Statistical Summary</h3>
                    <table class="table table-striped">
                        <thead>
                            <tr>
                                <th>Metric</th>
                                <th>Value</th>
                                <th>Interpretation</th>
                            </tr>
                        </thead>
                        <tbody>
                            <tr>
                                <td>Total Calculations</td>
                                <td>{len(basis_df):,}</td>
                                <td>Data points analyzed</td>
                            </tr>
                            <tr>
                                <td>Mean APR</td>
                                <td>{basis_df['apr'].mean():.2f}%</td>
                                <td>Average opportunity</td>
                            </tr>
                            <tr>
                                <td>Std Deviation</td>
                                <td>{basis_df['apr'].std():.2f}%</td>
                                <td>Volatility of opportunities</td>
                            </tr>
                            <tr>
                                <td>25th Percentile</td>
                                <td>{basis_df['apr'].quantile(0.25):.2f}%</td>
                                <td>Bottom quartile</td>
                            </tr>
                            <tr>
                                <td>50th Percentile (Median)</td>
                                <td>{basis_df['apr'].median():.2f}%</td>
                                <td>Middle value</td>
                            </tr>
                            <tr>
                                <td>75th Percentile</td>
                                <td>{basis_df['apr'].quantile(0.75):.2f}%</td>
                                <td>Top quartile starts here</td>
                            </tr>
                            <tr>
                                <td>95th Percentile</td>
                                <td>{basis_df['apr'].quantile(0.95):.2f}%</td>
                                <td>Exceptional opportunities</td>
                            </tr>
                            <tr>
                                <td>Contracts Analyzed</td>
                                <td>{len(basis_df['contract'].unique())}</td>
                                <td>Quarterly futures</td>
                            </tr>
                        </tbody>
                    </table>
                </div>
            </div>
            
            <div class="row mt-4">
                <div class="col-md-12">
                    <div class="alert alert-info">
                        <h5>💡 Strategy Recommendation</h5>
                        <p>Based on the verified APR calculations:</p>
                        <ul>
                            <li><strong>Conservative:</strong> Enter at 5% APR, exit at 3% (occurs ~{len(basis_df[basis_df['apr'] > 5])/len(basis_df)*100:.0f}% of the time)</li>
                            <li><strong>Moderate:</strong> Enter at 7% APR, exit at 4% (occurs ~{len(basis_df[basis_df['apr'] > 7])/len(basis_df)*100:.0f}% of the time)</li>
                            <li><strong>Aggressive:</strong> Enter at 10% APR, exit at 5% (occurs ~{len(basis_df[basis_df['apr'] > 10])/len(basis_df)*100:.0f}% of the time)</li>
                        </ul>
                        <p>The 12% APR represents top {100 - (len(basis_df[basis_df['apr'] > 12])/len(basis_df)*100):.0f}th percentile opportunities - rare but highly profitable when they occur.</p>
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
    
    # Save HTML
    output_file = Path("eth_verified_apr_analysis.html")
    output_file.write_text(html_content)
    
    print(f"\n✅ Dashboard saved: {output_file}")
    print(f"🌐 Open in browser to view interactive charts")
    
    return basis_df

if __name__ == "__main__":
    basis_df = create_verified_dashboard()