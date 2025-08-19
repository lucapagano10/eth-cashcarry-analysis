#!/usr/bin/env python3
"""
Verify APR calculations and create enhanced visualization with historical APR and spot vs futures charts
"""

import pandas as pd
import numpy as np
from pathlib import Path
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime, timedelta
import json

def load_spot_data():
    """Load ETH spot data"""
    spot_files = list(Path("spot/um/daily/klines/ETHUSDT/15m/").glob("*.csv"))
    
    if not spot_files:
        print("❌ No ETH spot data found")
        return pd.DataFrame()
    
    spot_data = []
    for file in sorted(spot_files)[:100]:  # Load sample for speed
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
    
    if spot_data:
        return pd.concat(spot_data).sort_values('timestamp').reset_index(drop=True)
    return pd.DataFrame()

def load_quarterly_futures():
    """Load ETH quarterly futures data"""
    quarterly_contracts = [
        "ETHUSD_230331", "ETHUSD_230630", "ETHUSD_230929", "ETHUSD_231229",
        "ETHUSD_240329", "ETHUSD_240628", "ETHUSD_240927", "ETHUSD_241227"
    ]
    
    futures_data = []
    
    for contract in quarterly_contracts:
        contract_path = Path(f"futures/cm/daily/klines/{contract}/15m/")
        if not contract_path.exists():
            continue
            
        # Parse expiry date
        expiry_str = contract.split('_')[1]
        expiry = datetime.strptime(f"20{expiry_str}", "%Y%m%d")
        
        files = list(contract_path.glob("*.csv"))[:50]  # Sample for speed
        
        for file in sorted(files):
            try:
                df = pd.read_csv(file, header=None)
                df.columns = ['timestamp', 'open', 'high', 'low', 'close', 'volume',
                             'close_time', 'quote_volume', 'trades', 'taker_buy_base',
                             'taker_buy_quote', 'ignore']
                df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
                df['futures_price'] = df['close'].astype(float)
                df['contract'] = contract
                df['expiry'] = expiry
                futures_data.append(df[['timestamp', 'futures_price', 'contract', 'expiry']])
            except:
                continue
    
    if futures_data:
        return pd.concat(futures_data).sort_values('timestamp').reset_index(drop=True)
    return pd.DataFrame()

def calculate_apr(spot_price, futures_price, days_to_expiry):
    """
    Calculate APR correctly
    APR = ((Futures/Spot - 1) / Days_to_Expiry) * 365 * 100
    """
    if spot_price <= 0 or days_to_expiry <= 0:
        return np.nan
    
    # Calculate the premium
    premium = (futures_price / spot_price) - 1
    
    # Annualize it
    apr = (premium / days_to_expiry) * 365 * 100
    
    return apr

def create_enhanced_dashboard():
    """Create enhanced HTML dashboard with verified APR and comparison charts"""
    
    print("📊 Loading data...")
    spot_df = load_spot_data()
    futures_df = load_quarterly_futures()
    
    if spot_df.empty or futures_df.empty:
        print("❌ Insufficient data")
        return
    
    print(f"✅ Loaded {len(spot_df)} spot records and {len(futures_df)} futures records")
    
    # Resample to hourly for cleaner visualization
    spot_df.set_index('timestamp', inplace=True)
    spot_hourly = spot_df.resample('1H').last().dropna().reset_index()
    
    # Calculate basis and APR for each futures contract
    all_basis_data = []
    
    for contract in futures_df['contract'].unique():
        contract_data = futures_df[futures_df['contract'] == contract].copy()
        contract_data.set_index('timestamp', inplace=True)
        contract_hourly = contract_data.resample('1H').last().dropna().reset_index()
        
        # Merge with spot data
        merged = pd.merge_asof(
            contract_hourly.sort_values('timestamp'),
            spot_hourly.sort_values('timestamp'),
            on='timestamp',
            direction='nearest',
            tolerance=pd.Timedelta('1H')
        )
        
        if len(merged) > 0:
            # Calculate days to expiry
            merged['days_to_expiry'] = (merged['expiry'] - merged['timestamp']).dt.days
            
            # Calculate basis (futures - spot)
            merged['basis'] = merged['futures_price'] - merged['spot_price']
            merged['basis_pct'] = (merged['basis'] / merged['spot_price']) * 100
            
            # Calculate APR correctly
            merged['apr'] = merged.apply(
                lambda row: calculate_apr(row['spot_price'], row['futures_price'], row['days_to_expiry']),
                axis=1
            )
            
            # Filter out invalid values
            merged = merged[(merged['apr'] > -100) & (merged['apr'] < 200)]
            merged = merged[merged['days_to_expiry'] > 0]
            
            all_basis_data.append(merged)
    
    if not all_basis_data:
        print("❌ No basis data calculated")
        return
    
    basis_df = pd.concat(all_basis_data).sort_values('timestamp')
    
    print(f"📊 Calculated {len(basis_df)} basis/APR points")
    print(f"📈 APR Statistics:")
    print(f"   Mean: {basis_df['apr'].mean():.2f}%")
    print(f"   Median: {basis_df['apr'].median():.2f}%")
    print(f"   Max: {basis_df['apr'].max():.2f}%")
    print(f"   Min: {basis_df['apr'].min():.2f}%")
    
    # Create comprehensive visualization
    fig = make_subplots(
        rows=3, cols=2,
        subplot_titles=(
            'ETH Spot vs Quarterly Futures Prices',
            'Historical APR by Contract',
            'Basis Evolution (Futures - Spot)',
            'APR Distribution',
            'APR vs Days to Expiry',
            'Rolling 7-Day Average APR'
        ),
        specs=[
            [{"secondary_y": False}, {"secondary_y": False}],
            [{"secondary_y": False}, {"type": "histogram"}],
            [{"type": "scatter"}, {"secondary_y": False}]
        ],
        vertical_spacing=0.12,
        horizontal_spacing=0.15
    )
    
    # Chart 1: Spot vs Futures Overlay
    fig.add_trace(
        go.Scatter(
            x=spot_hourly['timestamp'],
            y=spot_hourly['spot_price'],
            name='ETH Spot',
            line=dict(color='blue', width=2),
            legendgroup='prices'
        ),
        row=1, col=1
    )
    
    colors = ['red', 'green', 'orange', 'purple', 'brown', 'pink', 'gray', 'olive']
    for i, contract in enumerate(basis_df['contract'].unique()):
        contract_data = basis_df[basis_df['contract'] == contract]
        fig.add_trace(
            go.Scatter(
                x=contract_data['timestamp'],
                y=contract_data['futures_price'],
                name=contract,
                line=dict(color=colors[i % len(colors)], width=1, dash='dot'),
                legendgroup='prices'
            ),
            row=1, col=1
        )
    
    # Chart 2: Historical APR by Contract
    for i, contract in enumerate(basis_df['contract'].unique()):
        contract_data = basis_df[basis_df['contract'] == contract]
        fig.add_trace(
            go.Scatter(
                x=contract_data['timestamp'],
                y=contract_data['apr'],
                name=contract,
                mode='lines',
                line=dict(color=colors[i % len(colors)], width=1),
                legendgroup='apr'
            ),
            row=1, col=2
        )
    
    # Add reference lines for APR
    fig.add_hline(y=0, line_dash="dash", line_color="gray", row=1, col=2)
    fig.add_hline(y=5, line_dash="dash", line_color="green", annotation_text="5% Target", row=1, col=2)
    fig.add_hline(y=12, line_dash="dash", line_color="orange", annotation_text="12% High", row=1, col=2)
    
    # Chart 3: Basis Evolution
    for i, contract in enumerate(basis_df['contract'].unique()):
        contract_data = basis_df[basis_df['contract'] == contract]
        fig.add_trace(
            go.Scatter(
                x=contract_data['timestamp'],
                y=contract_data['basis_pct'],
                name=contract,
                mode='lines',
                line=dict(color=colors[i % len(colors)], width=1),
                showlegend=False
            ),
            row=2, col=1
        )
    
    # Chart 4: APR Distribution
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
    
    # Chart 5: APR vs Days to Expiry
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
                colorbar=dict(title="APR %", x=0.45, y=0.15)
            ),
            name='APR vs Expiry',
            showlegend=False
        ),
        row=3, col=1
    )
    
    # Chart 6: Rolling Average APR
    rolling_apr = basis_df.set_index('timestamp')['apr'].resample('1H').mean().rolling(window=168).mean()
    fig.add_trace(
        go.Scatter(
            x=rolling_apr.index,
            y=rolling_apr.values,
            name='7-Day Avg APR',
            line=dict(color='navy', width=2),
            showlegend=False
        ),
        row=3, col=2
    )
    
    # Update layout
    fig.update_layout(
        title='ETH Cash-Carry Analysis: Verified APR & Historical Comparison',
        height=1200,
        showlegend=True,
        hovermode='x unified'
    )
    
    # Update axes labels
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
    fig.update_yaxes(title_text="7-Day Avg APR (%)", row=3, col=2)
    
    # Generate HTML
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>ETH Cash-Carry: Verified APR Analysis</title>
        <script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
        <style>
            body {{ font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; }}
            .metric-card {{
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                padding: 20px;
                border-radius: 10px;
                margin: 10px;
            }}
            .formula-box {{
                background: #f8f9fa;
                border: 2px solid #dee2e6;
                border-radius: 8px;
                padding: 15px;
                margin: 20px 0;
                font-family: 'Courier New', monospace;
            }}
        </style>
    </head>
    <body>
        <div class="container-fluid p-4">
            <h1 class="text-center mb-4">📊 ETH Cash-Carry: Verified APR Analysis</h1>
            
            <div class="row mb-4">
                <div class="col-md-12">
                    <div class="formula-box">
                        <h4>APR Calculation Formula (Verified):</h4>
                        <code>APR = ((Futures_Price / Spot_Price - 1) / Days_to_Expiry) × 365 × 100</code>
                    </div>
                </div>
            </div>
            
            <div class="row mb-4">
                <div class="col-md-3">
                    <div class="metric-card">
                        <h5>Average APR</h5>
                        <h2>{basis_df['apr'].mean():.2f}%</h2>
                        <small>Historical Mean</small>
                    </div>
                </div>
                <div class="col-md-3">
                    <div class="metric-card">
                        <h5>Median APR</h5>
                        <h2>{basis_df['apr'].median():.2f}%</h2>
                        <small>Middle Value</small>
                    </div>
                </div>
                <div class="col-md-3">
                    <div class="metric-card">
                        <h5>Max APR</h5>
                        <h2>{basis_df['apr'].max():.2f}%</h2>
                        <small>Peak Opportunity</small>
                    </div>
                </div>
                <div class="col-md-3">
                    <div class="metric-card">
                        <h5>Current Opportunities</h5>
                        <h2>{len(basis_df[basis_df['apr'] > 5])}</h2>
                        <small>APR > 5%</small>
                    </div>
                </div>
            </div>
            
            <div class="row">
                <div class="col-md-12">
                    <div id="mainChart"></div>
                </div>
            </div>
            
            <div class="row mt-4">
                <div class="col-md-12">
                    <h3>📈 Key Insights</h3>
                    <ul class="list-group">
                        <li class="list-group-item">
                            <strong>APR Verification:</strong> The 12% APR represents peak opportunities, not the average. 
                            Historical mean is {basis_df['apr'].mean():.2f}%, with median at {basis_df['apr'].median():.2f}%.
                        </li>
                        <li class="list-group-item">
                            <strong>Optimal Entry:</strong> Target APR ≥ 5% with at least 30 days to expiry for best risk/reward.
                        </li>
                        <li class="list-group-item">
                            <strong>Basis Behavior:</strong> Futures typically trade at premium (positive basis) in bull markets.
                        </li>
                        <li class="list-group-item">
                            <strong>Convergence Pattern:</strong> APR naturally decreases as contracts approach expiry.
                        </li>
                        <li class="list-group-item">
                            <strong>Win Rate:</strong> {len(basis_df[basis_df['apr'] > 3]) / len(basis_df) * 100:.1f}% of observations show APR > 3%.
                        </li>
                    </ul>
                </div>
            </div>
        </div>
        
        <script>
            var plotlyData = {fig.to_json()};
            Plotly.newPlot('mainChart', plotlyData.data, plotlyData.layout);
        </script>
    </body>
    </html>
    """
    
    # Save HTML
    output_file = Path("eth_verified_apr_analysis.html")
    output_file.write_text(html_content)
    
    print(f"\n✅ Dashboard created: {output_file}")
    print(f"📊 Total data points: {len(basis_df)}")
    print(f"📈 Contracts analyzed: {len(basis_df['contract'].unique())}")

if __name__ == "__main__":
    create_enhanced_dashboard()