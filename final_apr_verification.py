#!/usr/bin/env python3
"""
Final APR verification with proper data loading and calculation
"""

import pandas as pd
import numpy as np
from pathlib import Path
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

def load_and_merge_data():
    """Load spot and futures data with proper merging"""
    
    print("📊 Loading spot and futures data...")
    
    # Load spot data for the relevant period (2022-2024)
    spot_path = Path("spot_15m_data/ETHUSDT_15m/data/spot/daily/klines/ETHUSDT/15m/")
    spot_files = sorted(spot_path.glob("*.csv"))
    
    # Filter for 2022-2024 files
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
    print(f"✅ Loaded {len(spot_df):,} spot records (2022-2024)")
    
    # Load all quarterly futures
    contracts = [
        "ETHUSD_230331", "ETHUSD_230630", "ETHUSD_230929", "ETHUSD_231229",
        "ETHUSD_240329", "ETHUSD_240628", "ETHUSD_240927", "ETHUSD_241227"
    ]
    
    all_basis_data = []
    
    for contract in contracts:
        contract_path = Path(f"quarterly_15m_data/{contract}_15m/data/futures/cm/daily/klines/{contract}/15m/")
        
        if not contract_path.exists():
            continue
        
        # Parse expiry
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
        
        # Resample both to hourly
        spot_hourly = spot_df.set_index('timestamp').resample('1h').last().dropna()
        futures_hourly = futures_df.set_index('timestamp').resample('1h').last().dropna()
        
        # Merge on timestamp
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
            
            # Calculate days to expiry
            merged['days_to_expiry'] = (merged['expiry'] - merged['timestamp']).dt.total_seconds() / 86400
            
            # Calculate basis
            merged['basis'] = merged['futures_price'] - merged['spot_price']
            merged['basis_pct'] = (merged['basis'] / merged['spot_price']) * 100
            
            # Calculate APR
            merged['apr'] = ((merged['futures_price'] / merged['spot_price'] - 1) / merged['days_to_expiry']) * 365 * 100
            
            # Filter reasonable values
            merged = merged[merged['days_to_expiry'] > 1]
            merged = merged[merged['apr'].between(-50, 200)]
            
            all_basis_data.append(merged)
            print(f"✅ {contract}: {len(merged)} calculations, APR range {merged['apr'].min():.1f}% to {merged['apr'].max():.1f}%")
    
    if all_basis_data:
        return pd.concat(all_basis_data).sort_values('timestamp')
    return pd.DataFrame()

def create_dashboard(basis_df):
    """Create comprehensive dashboard with verified calculations"""
    
    print(f"\n📊 VERIFIED APR STATISTICS:")
    print(f"   Total calculations: {len(basis_df):,}")
    print(f"   Mean APR: {basis_df['apr'].mean():.2f}%")
    print(f"   Median APR: {basis_df['apr'].median():.2f}%")
    print(f"   75th percentile: {basis_df['apr'].quantile(0.75):.2f}%")
    print(f"   95th percentile: {basis_df['apr'].quantile(0.95):.2f}%")
    print(f"   Max APR: {basis_df['apr'].max():.2f}%")
    
    print(f"\n📈 OPPORTUNITY ANALYSIS:")
    print(f"   APR > 5%: {(basis_df['apr'] > 5).sum():,} times ({(basis_df['apr'] > 5).mean()*100:.1f}%)")
    print(f"   APR > 10%: {(basis_df['apr'] > 10).sum():,} times ({(basis_df['apr'] > 10).mean()*100:.1f}%)")
    print(f"   APR > 12%: {(basis_df['apr'] > 12).sum():,} times ({(basis_df['apr'] > 12).mean()*100:.1f}%)")
    print(f"   APR > 15%: {(basis_df['apr'] > 15).sum():,} times ({(basis_df['apr'] > 15).mean()*100:.1f}%)")
    
    # Create visualizations
    fig = make_subplots(
        rows=2, cols=2,
        subplot_titles=(
            'ETH Spot vs All Quarterly Futures',
            'Historical APR Over Time',
            'APR Distribution',
            'APR vs Days to Expiry'
        ),
        specs=[
            [{"secondary_y": False}, {"secondary_y": False}],
            [{"type": "histogram"}, {"type": "scatter"}]
        ],
        vertical_spacing=0.15,
        horizontal_spacing=0.12
    )
    
    colors = ['#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4', '#FFEAA7', '#DDA0DD', '#98D8C8', '#F4A460']
    
    # 1. Spot vs Futures Prices
    # Get unique spot data
    spot_data = basis_df[['timestamp', 'spot_price']].drop_duplicates().sort_values('timestamp')
    fig.add_trace(
        go.Scatter(
            x=spot_data['timestamp'],
            y=spot_data['spot_price'],
            name='ETH Spot',
            line=dict(color='blue', width=2)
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
                line=dict(color=colors[i % len(colors)], width=1),
                opacity=0.7
            ),
            row=1, col=1
        )
    
    # 2. Historical APR
    for i, contract in enumerate(sorted(basis_df['contract'].unique())):
        contract_data = basis_df[basis_df['contract'] == contract]
        fig.add_trace(
            go.Scatter(
                x=contract_data['timestamp'],
                y=contract_data['apr'],
                name=contract.replace('ETHUSD_', ''),
                mode='lines',
                line=dict(color=colors[i % len(colors)], width=1)
            ),
            row=1, col=2
        )
    
    # Add reference lines
    fig.add_hline(y=5, line_dash="dash", line_color="green", annotation_text="5%", row=1, col=2)
    fig.add_hline(y=10, line_dash="dash", line_color="orange", annotation_text="10%", row=1, col=2)
    fig.add_hline(y=12, line_dash="dash", line_color="red", annotation_text="12%", row=1, col=2)
    
    # 3. APR Distribution
    fig.add_trace(
        go.Histogram(
            x=basis_df['apr'],
            nbinsx=50,
            name='APR Distribution',
            marker_color='lightblue'
        ),
        row=2, col=1
    )
    
    # 4. APR vs Days to Expiry
    fig.add_trace(
        go.Scatter(
            x=basis_df['days_to_expiry'],
            y=basis_df['apr'],
            mode='markers',
            marker=dict(
                size=3,
                color=basis_df['apr'],
                colorscale='Viridis',
                showscale=True,
                colorbar=dict(title="APR %", x=1.1)
            ),
            name='APR vs Expiry'
        ),
        row=2, col=2
    )
    
    # Update layout
    fig.update_layout(
        title='ETH Cash-Carry: Verified APR Analysis',
        height=800,
        showlegend=True
    )
    
    # Update axes
    fig.update_xaxes(title_text="Date", row=1, col=1)
    fig.update_yaxes(title_text="Price (USD)", row=1, col=1)
    fig.update_xaxes(title_text="Date", row=1, col=2)
    fig.update_yaxes(title_text="APR (%)", row=1, col=2)
    fig.update_xaxes(title_text="APR (%)", row=2, col=1)
    fig.update_yaxes(title_text="Frequency", row=2, col=1)
    fig.update_xaxes(title_text="Days to Expiry", row=2, col=2)
    fig.update_yaxes(title_text="APR (%)", row=2, col=2)
    
    # Generate HTML
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>ETH APR Verification</title>
        <script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
        <style>
            .metric-card {{
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                padding: 15px;
                border-radius: 10px;
                margin: 10px;
                text-align: center;
            }}
            .formula-box {{
                background: #f0f0f0;
                padding: 15px;
                border-radius: 8px;
                margin: 20px 0;
                font-family: monospace;
            }}
        </style>
    </head>
    <body>
        <div class="container-fluid p-4">
            <h1 class="text-center mb-4">📊 ETH Cash-Carry APR Verification</h1>
            
            <div class="formula-box">
                <strong>APR Formula:</strong> ((Futures/Spot - 1) / Days_to_Expiry) × 365 × 100
            </div>
            
            <div class="row">
                <div class="col-md-2">
                    <div class="metric-card">
                        <h5>Mean APR</h5>
                        <h3>{basis_df['apr'].mean():.2f}%</h3>
                    </div>
                </div>
                <div class="col-md-2">
                    <div class="metric-card">
                        <h5>Median APR</h5>
                        <h3>{basis_df['apr'].median():.2f}%</h3>
                    </div>
                </div>
                <div class="col-md-2">
                    <div class="metric-card">
                        <h5>75th %ile</h5>
                        <h3>{basis_df['apr'].quantile(0.75):.2f}%</h3>
                    </div>
                </div>
                <div class="col-md-2">
                    <div class="metric-card">
                        <h5>95th %ile</h5>
                        <h3>{basis_df['apr'].quantile(0.95):.2f}%</h3>
                    </div>
                </div>
                <div class="col-md-2">
                    <div class="metric-card">
                        <h5>> 10% APR</h5>
                        <h3>{(basis_df['apr'] > 10).mean()*100:.1f}%</h3>
                    </div>
                </div>
                <div class="col-md-2">
                    <div class="metric-card">
                        <h5>> 12% APR</h5>
                        <h3>{(basis_df['apr'] > 12).mean()*100:.1f}%</h3>
                    </div>
                </div>
            </div>
            
            <div id="mainChart" class="mt-4"></div>
            
            <div class="alert alert-info mt-4">
                <h5>✅ APR Verification Results:</h5>
                <ul>
                    <li>The 12% APR threshold occurs {(basis_df['apr'] > 12).mean()*100:.1f}% of the time - it's a high opportunity signal, not the average</li>
                    <li>Mean APR of {basis_df['apr'].mean():.2f}% represents typical market conditions</li>
                    <li>Best entry points: APR > 10% (occurs {(basis_df['apr'] > 10).mean()*100:.1f}% of the time)</li>
                    <li>Conservative entry: APR > 5% (occurs {(basis_df['apr'] > 5).mean()*100:.1f}% of the time)</li>
                </ul>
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
    output_file = Path("eth_apr_verified_final.html")
    output_file.write_text(html_content)
    print(f"\n✅ Dashboard saved: {output_file}")
    
    return basis_df

if __name__ == "__main__":
    basis_df = load_and_merge_data()
    if not basis_df.empty:
        create_dashboard(basis_df)
    else:
        print("❌ No data to analyze")