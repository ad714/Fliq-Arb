# FLIQ ARB | Intelligence Decision Engine

A high-frequency arbitrage system designed to detect and exploit price discrepancies between **Binance BTC/USDT** movements and **Fliq Prediction Markets**.

---

## 🚀 Execution Guide

### 1. Start the Engine
Runs the decision logic, monitors Binance WebSockets, and scans Fliq orderbooks.
```powershell
python operation/phase3_v1_decision_engine_dryrun.py
```

### 2. Start the Cockpit (Dashboard)
Starts a FastAPI server to visualize live market data, arbitrage signals, and competitor IDs.
```powershell
python operation/dashboard_server.py
```
**Access URL**: `http://localhost:8000`

---

## 🛠 Project Structure

*   **`operation/`**: Core production files (Engine, Dashboard, UI).
*   **`telemetry_data/`**: Live trade logs (`phase3_dryrun_results.csv`), win/loss stats, and real-time state.
*   **`tools_diag/`**: 20+ diagnostic tools for orderbook probing and "Sniper" (competitor) analysis.
*   **`legacy_archive/`**: Initial research phases and experimental scripts.

---

## 📈 Evolution Timeline & Key Features

### Phase 1: Foundation
*   Reverse-engineered Fliq Question and Order APIs.
*   Built the first "Cutoff" detector to find the exact millisecond markets freeze.

### Phase 2: Signal Calibration
*   Integrated real-time Binance WebSocket streams.
*   Identified the **$12 BTC Move** threshold as the optimal trigger for a 5-minute candle.

### Phase 3: The Intelligence Cockpit & Sniper Defense
*   **VWAP Aggregation**: Logic to calculate true entry price by merging "YES" asks and "NO" bids.
*   **Sniper Tracking**: Real-time extraction of competitor User IDs from the orderbook.
*   **Momentum Persistence Guard**: Added a **5-second stay-above** rule to prevent "Flash Retrace" losses.
*   **Automated Validation**: Integrated Binance kline data to verify trade outcomes (Settlement Engine).

---

## 🛡 Security & Edge
*   **Latency Defense**: The engine operates on the directDSS (DSS) API layer, bypassing slower frontend routes.
*   **Front-Running Prevention**: By executing as soon as a $12 move is detected (often at T-180s), we beat the "Snipers" who wait for the final 60 seconds.
*   **Conservative VWAP**: Any unfilled portion of a requested size is priced at $1.00 (worst case) to ensure our Edge calculation is always realistic.

---

## 🔮 Next Steps
1.  **Latency Optimization**: Analyze competitor "Buy Time" signatures to further front-run known bots.
2.  **Aptos Execution**: Integrate the `aptos-sdk` to transition from "Dry Run" to "Real Fund" execution.
3.  **Multi-Asset Scaling**: Expand detection to ETH and SOL markets using the same modular engine logic.

---
*Created by Antigravity Intelligence Decision Engine.*
