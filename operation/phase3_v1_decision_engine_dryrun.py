import asyncio
import json
import time
from datetime import datetime, timezone, timedelta
import websockets
import os
import csv
import aiohttp

# Base Directory Resolution
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "..", "telemetry_data")

# Timezone
IST = timezone(timedelta(hours=5, minutes=30))

# Configuration
SYMBOL = "BTCUSDT"
INTERVAL_MINS = 5
FLIQ_QUESTION_API = "https://auto-question.fliq.one/question"
ORDERS_API = "https://api-dss.fliq.one/orders"

# Calibration
ESTIMATED_CUTOFF_SECONDS = 90  
MIN_PRICE_MOVE_BTC = 12.0      
PROB_THRESHOLD = 0.05          
ORDER_SIZE_USD = 1.0           
LOG_FILE = os.path.join(DATA_DIR, "phase3_dryrun_results.csv")
STATS_FILE = os.path.join(DATA_DIR, "backtest_stats.json")

class DecisionEngineV1:
    def __init__(self):
        self.binance_open = None
        self.binance_now = None
        self.current_market = None
        self.last_fliq_update = 0
        self.session = None
        self.pending_settlements = set()
        self.processed_qids = set() 
        self.market_history = {} # Stores {qid: {delta, fill, depth, timestamp}}
        self.stats = {"wins": 0, "losses": 0, "total_pnl": 0.0}
        self.top_competitors = []
        self.signal_start_ts = 0
        self.load_stats()
        self.init_log()

    def load_stats(self):
        if os.path.exists(STATS_FILE):
            try:
                with open(STATS_FILE, "r") as f:
                    self.stats = json.load(f)
            except: pass

    def save_stats(self):
        with open(STATS_FILE, "w") as f:
            json.dump(self.stats, f)

    def init_log(self):
        self.cols = ["timestamp_ist", "qid", "secs_to_end", "binance_delta", "fill_price", "binance_open", "binance_close", "signal", "outcome", "pnl", "reason", "market_link"]
        if not os.path.exists(LOG_FILE):
            with open(LOG_FILE, "w", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=self.cols)
                writer.writeheader()
        else:
            try:
                with open(LOG_FILE, "r") as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        qid_str = str(row["qid"])
                        self.processed_qids.add(qid_str)
                        if row.get("outcome") == "PENDING":
                            self.pending_settlements.add(qid_str)
            except: pass

    def get_fliq_link(self, q):
        hdr = q.get("blockchainMetadata", {}).get("questionHeader", "")
        slug = "".join(c if c.isalnum() else "-" for c in hdr.lower()).strip("-")
        while "--" in slug: slug = slug.replace("--", "-")
        return f"https://www.fliq.one/question/{slug}-{q.get('questionId')}/"

    async def get_candle_data(self, target_ts):
        # Fetch actual candle open/close for validation
        start_ts = int(target_ts * 1000)
        url = "https://api.binance.com/api/v3/klines"
        params = {"symbol": SYMBOL, "interval": "5m", "startTime": start_ts, "limit": 1}
        try:
            async with self.session.get(url, params=params, timeout=3) as r:
                data = await r.json()
                return float(data[0][1]), float(data[0][4]) # Open, Close
        except: return None, None

    async def check_settlements(self):
        while True:
            await asyncio.sleep(45) 
            if not self.pending_settlements: continue
            
            to_remove = set()
            for qid in list(self.pending_settlements):
                try:
                    url = FLIQ_QUESTION_API
                    filters = {"ints": {"questionId": [int(qid)]}}
                    async with self.session.get(url, params={"filters": json.dumps(filters)}) as r:
                        data = await r.json()
                        questions = data.get("questions", [])
                        if not questions: continue
                        
                        q = questions[0]
                        if q.get("isSettled"):
                            resolution = q.get("resolution") 
                            if not resolution: continue

                            # Fetch Validation Data
                            end_ts = q["blockchainMetadata"]["questionEndTime"]
                            candle_start = end_ts - 300 # 5 min candle starts 300s before end
                            b_open, b_close = await self.get_candle_data(candle_start)

                            rows = []
                            with open(LOG_FILE, "r") as f:
                                reader = csv.DictReader(f)
                                rows = list(reader)
                            
                            found = False
                            for row in rows:
                                if str(row["qid"]) == str(qid) and row["outcome"] == "PENDING":
                                    last_signal = row["signal"]
                                    entry_price = float(row["fill_price"])
                                    
                                    won = (last_signal == "BUY_YES" and resolution == 1) or \
                                          (last_signal == "BUY_NO" and resolution == 2)
                                    
                                    profit = (1.0 - entry_price) if won else -entry_price
                                    self.stats["wins" if won else "losses"] += 1
                                    self.stats["total_pnl"] += profit
                                    
                                    row["outcome"] = "WIN" if won else "LOSS"
                                    row["pnl"] = round(profit, 2)
                                    row["binance_open"] = b_open or row.get("binance_open", 0)
                                    row["binance_close"] = b_close or 0
                                    row["reason"] = f"Settled: {'GREEN' if resolution==1 else 'RED'} (In:{round(b_open or 0,1)} Out:{round(b_close or 0,1)})"
                                    found = True
                            
                            if found:
                                self.save_stats()
                                with open(LOG_FILE, "w", newline="") as f:
                                    writer = csv.DictWriter(f, fieldnames=self.cols)
                                    writer.writeheader()
                                    writer.writerows(rows)
                            to_remove.add(qid)
                except Exception: pass
            
            for qid in to_remove:
                self.pending_settlements.discard(qid)

    async def get_market_metrics(self, market_id, size_usd):
        # Synthetic Liquidity: A Bid on NO is an Ask for YES (Price = 1.0 - BidPrice)
        mid_yes_raw = self.current_market.get("yesTokenMarketId")
        mid_no_raw = self.current_market.get("noTokenMarketId")
        if not mid_yes_raw or not mid_no_raw: return 1.0, 0.0
        
        mid_yes = int(mid_yes_raw)
        mid_no = int(mid_no_raw)
        target_id_int = int(market_id)

        target_is_yes = (target_id_int == mid_yes)
        params = {
            "market_id": f"in.({mid_yes},{mid_no})",
            "order_status": "eq.open",
            "remaining_size": "gt.0",
            "limit": 100
        }
        
        try:
            async with self.session.get(ORDERS_API, params=params, timeout=3) as r:
                orders = await r.json()
                if not orders: return 1.0, 0.0
                
                synthetic_asks = []
                current_users = []
                for o in orders:
                    o_mid = int(o["market_id"])
                    o_dir = o["direction"]
                    o_price = float(o["price"]) / 1000.0
                    o_size = float(o["remaining_size"]) / 100.0 # Scaling Factor Guess
                    o_user = o.get("user_id", "Unknown")[:8]
                    
                    if target_is_yes:
                        if o_mid == mid_yes and o_dir == "ask":
                            synthetic_asks.append({"p": o_price, "s": o_size})
                            current_users.append(o_user)
                        elif o_mid == mid_no and o_dir == "bid":
                            synthetic_asks.append({"p": 1.0 - o_price, "s": o_size})
                            current_users.append(o_user)
                    else: # Targeting NO
                        if o_mid == mid_no and o_dir == "ask":
                            synthetic_asks.append({"p": o_price, "s": o_size})
                            current_users.append(o_user)
                        elif o_mid == mid_yes and o_dir == "bid":
                            synthetic_asks.append({"p": 1.0 - o_price, "s": o_size})
                            current_users.append(o_user)

                self.top_competitors = list(set(current_users))[:5]
                if not synthetic_asks: return 1.0, 0.0
                synthetic_asks.sort(key=lambda x: x["p"])
                
                total_captured_usd = 0; total_tokens = 0; remaining_usd = size_usd; depth_usd = 0
                for a in synthetic_asks:
                    price = a["p"]
                    size = a["s"]
                    capacity = price * size
                    depth_usd += capacity
                    
                    if remaining_usd > 0 and price > 0:
                        fill_amt = min(remaining_usd, capacity)
                        total_tokens += fill_amt / price
                        total_captured_usd += fill_amt
                        remaining_usd -= fill_amt
                
                # If we couldn't fill the whole size_usd, assume the remainder is filled at Price 1.0 (worst case)
                if remaining_usd > 0:
                    total_tokens += remaining_usd / 1.0
                    total_captured_usd += remaining_usd
                
                vwap = total_captured_usd / total_tokens if total_tokens > 0 else 1.0
                return vwap, depth_usd
        except Exception as e:
            print(f"Error fetching orders: {e}")
            return 1.0, 0.0

    async def fetch_active_market(self, btc_ts):
        # We strictly want the NEAREST 5-minute BTC market.
        # Jumping ahead to further markets (like 15m or 1h) confuses the logs and the timer.
        filters = {
            "booleans": {"isSettled": False}, 
            "blockchainMetadataNumericRanges": {"questionEndTime": {"gte": int(btc_ts)}}, 
            "nulls": {"parentQuestionId": True}
        }
        params = {"limit": 20, "sortBy": "questionEndTime", "sortOrder": "asc", "filters": json.dumps(filters), "quoteCoin": "WrappedCoin"}
        try:
            async with self.session.get(FLIQ_QUESTION_API, params=params, timeout=5) as r:
                data = await r.json()
                qs = data.get("questions", [])
                
                # Priority 1: BTC + category == "5 min"
                btc_5m = [q for q in qs if "BTC" in (q.get("tags") or []) and q.get("category") == "5 min"]
                if btc_5m: return btc_5m[0]
                
                # Priority 2: Any BTC market (fallback if category name changed)
                btc_any = [q for q in qs if "BTC" in (q.get("tags") or [])]
                if btc_any: return btc_any[0]
                
                # Priority 3: First available market with market IDs
                candidates = [q for q in qs if q.get("yesTokenMarketId")]
                if candidates: return candidates[0]
        except Exception: pass
        return None

    async def get_candle_open(self, trade_ts):
        dt = datetime.fromtimestamp(trade_ts, tz=timezone.utc)
        minute = (dt.minute // 5) * 5
        candle_start = dt.replace(minute=minute, second=0, microsecond=0)
        start_ts = int(candle_start.timestamp() * 1000)
        url = "https://api.binance.com/api/v3/klines"
        params = {"symbol": SYMBOL, "interval": "5m", "startTime": start_ts, "limit": 1}
        try:
            async with self.session.get(url, params=params, timeout=3) as r:
                data = await r.json()
                return float(data[0][1])
        except: return self.binance_now

    def generate_skip_reason(self, delta, fill, depth):
        if depth <= 0: return "MM Inactivity (Zero Depth)"
        if depth < ORDER_SIZE_USD * 0.5: return f"Insuff. Liquidity (${round(depth,1)} < 50% Req)"
        if abs(delta) < MIN_PRICE_MOVE_BTC: return f"Volatility ${round(abs(delta),1)} < ${MIN_PRICE_MOVE_BTC}"
        if (1.0 - fill) <= PROB_THRESHOLD: return f"Slippage: Price ${round(fill,2)} (Edge < {int(PROB_THRESHOLD*100)}%)"
        return "Market Efficiency/Threshold"

    def log_result(self, qid, delta, fill, signal, outcome, reason):
        qid_str = str(qid)
        if qid_str in self.processed_qids and outcome == "SKIPPED": return
        if qid_str in self.pending_settlements and outcome == "PENDING": return
        if outcome == "SKIPPED" and qid_str in self.pending_settlements: return

        new_row = {
            "timestamp_ist": datetime.now(IST).isoformat(),
            "qid": qid_str, "secs_to_end": 0, "binance_delta": round(delta, 2),
            "fill_price": round(fill, 3), 
            "binance_open": round(self.binance_open or 0, 2),
            "binance_close": 0.0,
            "signal": signal, "outcome": outcome, "pnl": 0.0, "reason": reason,
            "market_link": self.get_fliq_link(self.current_market) if self.current_market else ""
        }
        
        print(f"\n[INTERNAL LOG] {qid_str} | {outcome} | {reason}")
        
        file_exists = os.path.exists(LOG_FILE)
        with open(LOG_FILE, "a", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=self.cols)
            if not file_exists: writer.writeheader()
            writer.writerow(new_row)
        
        self.processed_qids.add(qid_str)
        if outcome == "PENDING": self.pending_settlements.add(qid_str)

    def write_live_state(self, status, fill, depth, edge, signal, delta, end_ts, btc_ts):
        win_rate = (self.stats["wins"] / (self.stats["wins"] + self.stats["losses"]) * 100) if (self.stats["wins"] + self.stats["losses"]) > 0 else 0
        
        hdr = self.current_market.get("blockchainMetadata", {}).get("questionHeader", "N/A") if self.current_market else "N/A"
        if not hdr or hdr == "N/A":
            hdr = f"BTC 5m Cycle (Ends {datetime.fromtimestamp(end_ts, tz=IST).strftime('%H:%M')})"
        
        narrative = "Engine active. Scanning orderbooks..."
        if signal != "WAIT":
             narrative = f"SIGNAL ATTAINED! BTC Δ: ${round(delta,1)}. Buying {'YES' if 'YES' in signal else 'NO'} @ ${round(fill,2)}."
        elif status == "FROZEN":
             narrative = "Cycle Locked. Evaluating final results for settlement."
        elif status == "CRITICAL":
             if depth <= 0: narrative = "MM Latch Warning: No sell orders found on book. Waiting for MM to move."
             elif abs(delta) < MIN_PRICE_MOVE_BTC: narrative = f"Watching: BTC move (${round(delta,1)}) < threshold (${MIN_PRICE_MOVE_BTC})."
             else: narrative = f"Skip Analysis: Edge low (Price ${round(fill,2)}). Market is too efficient."
        elif depth <= 0:
             narrative = "Pre-Cycle: Scanning market candidates. Waiting for liquidity to appear."

        state = {
            "last_update_ist": datetime.now(IST).isoformat(),
            "last_update_utc": datetime.now(timezone.utc).isoformat(),
            "status": status, "narrative": narrative,
            "qid": self.current_market.get("questionId") if self.current_market else "N/A",
            "market_header": hdr,
            "seconds_to_end": int(end_ts - btc_ts) if end_ts else 0,
            "binance_delta": round(delta, 2), "vwap": round(fill, 3),
            "odds_pct": f"{round(fill * 100, 1)}%", "potential_profit": f"${round(1.0 - fill, 2)}",
            "edge": round(edge, 2), "signal": signal,
            "total_pnl": round(self.stats["total_pnl"], 2), 
            "win_rate": round(win_rate, 1), 
            "trade_count": self.stats["wins"] + self.stats["losses"],
            "top_competitors": self.top_competitors
        }
        with open(os.path.join(DATA_DIR, "live_state.json"), "w") as f:
            json.dump(state, f)

    async def run(self):
        self.session = aiohttp.ClientSession()
        asyncio.create_task(self.check_settlements())
        print("--- Fliq Engine v6 (Direct Aggregation) ---")
        
        last_print = 0
        while True:
            try:
                async with websockets.connect(f"wss://stream.binance.com:9443/ws/{SYMBOL.lower()}@trade", ping_interval=None) as ws:
                    async for msg in ws:
                        data = json.loads(msg)
                        self.binance_now = float(data['p'])
                        trade_ts = data['T'] / 1000
                        
                        if time.time() - self.last_fliq_update > 5:
                            new_market = await self.fetch_active_market(trade_ts)
                            # Logic: If we switch markets, make sure the old one was logged
                            if new_market and self.current_market and str(new_market["questionId"]) != str(self.current_market["questionId"]):
                                old_qid = str(self.current_market["questionId"])
                                if old_qid not in self.processed_qids:
                                    # Use historical data for the OLD market to avoid stale transition logs
                                    hist = self.market_history.get(old_qid, {"delta": 0, "fill": 0.5, "depth": 0})
                                    reason = self.generate_skip_reason(hist["delta"], hist["fill"], hist["depth"])
                                    self.log_result(old_qid, hist["delta"], hist["fill"], "SKIP", "SKIPPED", reason)
                            
                            self.current_market = new_market
                            self.last_fliq_update = time.time()
                            if self.current_market: self.binance_open = await self.get_candle_open(trade_ts)
                        
                        if not self.current_market or not self.binance_open: continue

                        qid = str(self.current_market["questionId"])
                        end_ts = self.current_market["blockchainMetadata"]["questionEndTime"]
                        delta = self.binance_now - self.binance_open
                        time_to_freeze = (end_ts - trade_ts) - ESTIMATED_CUTOFF_SECONDS
                        
                        # Fetch Live Metrics
                        target_id = self.current_market["yesTokenMarketId"] if delta > 0 else self.current_market["noTokenMarketId"]
                        fill, depth = await self.get_market_metrics(target_id, ORDER_SIZE_USD)
                        edge = 1.0 - fill
                        
                        # Store state in history so transition logs are accurate
                        self.market_history[qid] = {"delta": delta, "fill": fill, "depth": depth, "ts": trade_ts}

                        status = "WATCHING"; signal = "WAIT"

                        if 0 < time_to_freeze < 60:
                            status = "CRITICAL"
                            sig_type = "BUY_YES" if delta > 0 else "BUY_NO"
                            
                            if abs(delta) >= MIN_PRICE_MOVE_BTC:
                                if edge > PROB_THRESHOLD and depth > 0:
                                    if self.signal_start_ts == 0: self.signal_start_ts = trade_ts
                                    
                                    # Persistence Check: Require 5s of stable momentum
                                    if (trade_ts - self.signal_start_ts) >= 5:
                                        signal = sig_type
                                        side = "YES" if "YES" in signal else "NO"
                                        self.log_result(qid, delta, fill, signal, "PENDING", f"Arbitrage Detected: {side}")
                                else:
                                    self.signal_start_ts = 0
                            else:
                                self.signal_start_ts = 0

                        elif time_to_freeze <= 0:
                            status = "FROZEN"
                            if qid not in self.processed_qids:
                                reason = self.generate_skip_reason(delta, fill, depth)
                                self.log_result(qid, delta, fill, "SKIP", "SKIPPED", reason)
                                
                        else: status = f"T-{int(time_to_freeze)}s"

                        self.write_live_state(status, fill, depth, edge, signal, delta, end_ts, trade_ts)
                        
                        if time.time() - last_print > 1:
                            print(f"\r[{datetime.now(IST).strftime('%H:%M:%S')}] [{status:8s}] Δ:{delta:+6.1f} | Market:{qid} | Depth:${depth:5.1f}", end="", flush=True)
                            last_print = time.time()
            except Exception as e:
                print(f"\nEngine Error: {e}")
                await asyncio.sleep(5)

if __name__ == "__main__":
    engine = DecisionEngineV1()
    asyncio.run(engine.run())
