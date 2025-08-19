# ETH Cash-Carry Analysis

A comprehensive quantitative analysis of ETH cash-carry arbitrage opportunities using real Binance data.

## 📊 Overview

This project analyzes ETH quarterly futures vs spot arbitrage using historical data from 8 quarterly contracts (2022-2024). The analysis is based on **33,853 real calculations** from actual Binance trading data.

## 🎯 Key Findings

- **Mean APR**: 7.85% (historical average)
- **12% APR Threshold**: Occurs 19.7% of the time (high-opportunity signal)
- **>10% APR Opportunities**: 30.2% frequency
- **Conservative 5% APR**: 57.5% frequency

## 📈 Strategy Framework

| Strategy | Entry APR | Frequency | Risk Level |
|----------|-----------|-----------|------------|
| Conservative | ≥ 5% | 57.5% | Low |
| Moderate | ≥ 8% | 40.6% | Medium |
| Aggressive | ≥ 12% | 19.7% | High |
| Ultra | ≥ 15% | 11.1% | Very High |

## 🔧 Data Sources

- **Spot Data**: ETHUSDT 15-minute candles (2017-2025)
- **Futures Data**: 8 quarterly contracts (ETHUSD_YYMMDD format)
- **Download Tool**: [binance-bulk-downloader](https://github.com/aoki-h-jp/binance-bulk-downloader)
- **Time Period**: 2022-2024 (full contract lifecycles)

## 📊 Dashboard

Generate and open the interactive dashboard:

```bash
python create_final_real_data_dashboard.py
# Opens eth_cashcarry_REAL_DATA_ONLY.html
```

Features:
- Dark minimalistic design
- Real-time spot vs futures price overlay
- Historical APR time series by contract
- Statistical distributions and correlations
- Term structure analysis (APR vs days to expiry)

## 🧮 APR Calculation

```
APR = ((Futures_Price / Spot_Price - 1) / Days_to_Expiry) × 365 × 100
```

## 📁 Key Files

- `create_final_real_data_dashboard.py` - Main dashboard generator
- `final_apr_verification.py` - APR calculation verification
- `download_all_quarterly.py` - Data download script
- `quarterly_15m_data/` - Raw quarterly futures data (sample files included)
- `spot_15m_data/` - Raw spot data (sample files included)
- Generated: `eth_cashcarry_REAL_DATA_ONLY.html` - Interactive dashboard

## 🚀 Usage

1. **Download Data**:
   ```bash
   python download_all_quarterly.py
   python download_eth_spot.py
   ```

2. **Generate Analysis**:
   ```bash
   python create_final_real_data_dashboard.py
   ```

3. **View Results**:
   Open generated `eth_cashcarry_REAL_DATA_ONLY.html` in browser

## 📊 Contract Coverage

- ETHUSD_230331 (4,176 calculations)
- ETHUSD_230630 (4,223 calculations)
- ETHUSD_230929 (4,281 calculations)
- ETHUSD_231229 (4,240 calculations)
- ETHUSD_240329 (4,285 calculations)
- ETHUSD_240628 (4,264 calculations)
- ETHUSD_240927 (4,176 calculations)
- ETHUSD_241227 (4,208 calculations)

## ⚠️ Disclaimer

This analysis is for educational and research purposes only. Past performance does not guarantee future results. Always conduct your own research and risk assessment before trading.

## 🔗 Dependencies

- pandas
- numpy
- plotly
- datetime
- pathlib
- binance-bulk-downloader

---

*Generated using real Binance data with no simulations or mocking.*