import asyncio
import json
import time
from datetime import datetime, timezone
import websockets
import os
import csv
import aiohttp

# Configuration
SYMBOL = "BTCUSDT"
INTERVAL_MINS = 5
FLIQ_QUESTION_API = "https://auto-question.fliq.one/question"
PRICE_LEVELS_API = "https://api-dss.fliq.one/price_levels"

# Calibration
ESTIMATED_CUTOFF_SECONDS = 95  
MIN_PRICE_MOVE_BTC = 15.0      
PROB_THRESHOLD = 0.15          
ORDER_SIZE_USD = 1.0           # Using $1 as the base for hypothetical profit
LOG_FILE = "phase3_dryrun_results.csv"
STATS_FILE = "backtest_stats.json"

class DecisionEngineV1:
    def __init__(self):
        self.binance_open = None
        self.binance_now = None
        self.current_market = None
        self.last_fliq_update = 0
        self.session = None
        self.pending_settlements = set()
        self.stats = {"wins": 0, "losses": 0, "total_pnl": 0.0}
        self.load_stats()
        self.init_log()

    def load_stats(self):
        if os.path.exists(STATS_FILE):
            with open(STATS_FILE, "r") as f:
                self.stats = json.load(f)

    def save_stats(self):
        with open(STATS_FILE, "w") as f:
            json.dump(self.stats, f)

    def init_log(self):
        if not os.path.exists(LOG_FILE):
            with open(LOG_FILE, "w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow([
                    "timestamp", "qid", "secs_to_end", "binance_delta", 
                    "fill_price", "post_trade_price", "liq_depth_usd", "signal", "edge", "result"
                ])

    async def check_settlements(self):
        """Periodically checks if previously signaled markets have settled to calculate PNL."""
        while True:
            await asyncio.sleep(60) # Only check every minute
            to_remove = set()
            for qid in list(self.pending_settlements):
                try:
                    url = f"https://auto-question.fliq.one/question"
                    params = {"filters": json.dumps({"ints": {"questionId": [int(qid)]}})}
                    async with self.session.get(url, params=params) as r:
                        data = await r.json()
                        questions = data.get("questions", [])
                        if not questions: continue
                        
                        q = questions[0]
                        if q.get("isSettled"):
                            # Logic: If signal was BUY_YES, we win if resolution = 1
                            # resolution: 1=YES, 2=NO
                            resolution = q.get("resolution")
                            # We need to find the signal in our history to know what we bet
                            signaled_direction = None
                            entry_price = 0.5
                            
                            with open(LOG_FILE, "r") as f:
                                reader = csv.DictReader(f)
                                for row in reader:
                                    if row["qid"] == str(qid):
                                        signaled_direction = row["signal"]
                                        entry_price = float(row["fill_price"])
                                        break
                            
                            if signaled_direction:
                                won = (signaled_direction == "BUY_YES" and resolution == 1) or \
                                      (signaled_direction == "BUY_NO" and resolution == 2)
                                
                                profit = (1.0 - entry_price) if won else -entry_price
                                
                                self.stats["wins" if won else "losses"] += 1
                                self.stats["total_pnl"] += profit
                                self.save_stats()
                                to_remove.add(qid)
                except Exception as e:
                    print(f"Error checking settlement for {qid}: {e}")
            
            for qid in to_remove:
                self.pending_settlements.remove(qid)

    async def fetch_binance_open(self):
        url = "https://api.binance.com/api/v3/klines"
        params = {"symbol": SYMBOL, "interval": f"{INTERVAL_MINS}m", "limit": 1}
        try:
            async with self.session.get(url, params=params, timeout=5) as r:
                data = await r.json()
                if data:
                    self.binance_open = float(data[0][1])
                    print(f"[Binance] Current {INTERVAL_MINS}m candle open: {self.binance_open}")
        except Exception as e:
            print(f"Error fetching Binance open: {e}")

    async def get_market_metrics(self, market_id, size_usd):
        params = {
            "market_id": f"eq.{market_id}",
            "direction": "eq.ask",
            "order": "price.asc",
            "limit": 10
        }
        try:
            async with self.session.get(PRICE_LEVELS_API, params=params, timeout=2) as r:
                levels = await r.json()
                if not levels: return 1.0, 1.0, 0.0
                
                total_filled_usd = 0
                total_tokens = 0
                remaining_usd = size_usd
                depth_usd = 0
                post_trade_price = 0
                
                for lv in levels:
                    price = (float(lv["price"]) / 1000.0)
                    level_usd_capacity = price * float(lv["total_size"])
                    depth_usd += level_usd_capacity
                    
                    if remaining_usd > 0:
                        if remaining_usd <= level_usd_capacity:
                            tokens_from_level = remaining_usd / price
                            total_tokens += tokens_from_level
                            total_filled_usd += remaining_usd
                            remaining_usd = 0
                            post_trade_price = price
                        else:
                            total_tokens += float(lv["total_size"])
                            total_filled_usd += level_usd_capacity
                            remaining_usd -= level_usd_capacity
                
                if remaining_usd > 0:
                    last_price = float(levels[-1]["price"]) / 1000.0
                    post_trade_price = min(1.0, last_price * 1.5)
                    total_tokens += remaining_usd / post_trade_price
                    total_filled_usd += remaining_usd
                elif post_trade_price == 0:
                    post_trade_price = float(levels[-1]["price"]) / 1000.0

                vwap = total_filled_usd / total_tokens if total_tokens > 0 else 1.0
                return vwap, post_trade_price, depth_usd
        except Exception:
            return 1.0, 1.0, 0.0

    async def fetch_active_market(self):
        now_ts = int(time.time())
        filters = {
            "booleans": {"isSettled": False},
            "blockchainMetadataNumericRanges": {
                "questionEndTime": {"gte": now_ts, "lte": now_ts + 900}
            },
            "nulls": {"parentQuestionId": True}
        }
        params = {
            "limit": 5, "sortBy": "totalVolume", "sortOrder": "desc",
            "filters": json.dumps(filters), "quoteCoin": "WrappedCoin"
        }
        try:
            async with self.session.get(FLIQ_QUESTION_API, params=params, timeout=5) as r:
                json_data = await r.json()
                data = json_data.get("questions", [])
                if data:
                    data.sort(key=lambda x: x["blockchainMetadata"]["questionEndTime"])
                    return data[0]
        except Exception:
            pass
        return None

    def log_signal(self, qid, secs, delta, fill, post, depth, signal, edge):
        with open(LOG_FILE, "a", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                datetime.now(timezone.utc).isoformat(),
                qid, int(secs), round(delta, 2), 
                round(fill, 3), round(post, 3), round(depth, 2), signal, round(edge, 2), "PENDING"
            ])
        self.pending_settlements.add(qid)

    def write_live_state(self, status, fill, post, depth, edge, signal, delta, end_ts):
        win_rate = (self.stats["wins"] / (self.stats["wins"] + self.stats["losses"])) * 100 if (self.stats["wins"] + self.stats["losses"]) > 0 else 0
        state = {
            "last_update": datetime.now(timezone.utc).isoformat(),
            "status": status,
            "qid": self.current_market["questionId"] if self.current_market else "N/A",
            "market_header": self.current_market.get("header", "N/A") if self.current_market else "N/A",
            "seconds_to_end": int(end_ts - time.time()) if end_ts else 0,
            "binance_delta": round(delta, 2),
            "vwap": round(fill, 3),
            "post_price": round(post, 3),
            "depth_usd": round(depth, 2),
            "edge": round(edge, 2),
            "signal": signal,
            "binance_open": self.binance_open,
            "binance_now": self.binance_now,
            "total_pnl": round(self.stats["total_pnl"], 2),
            "win_rate": round(win_rate, 1),
            "trade_count": self.stats["wins"] + self.stats["losses"]
        }
        try:
            with open("live_state.json", "w") as f:
                json.dump(state, f)
        except:
            pass

    async def run(self):
        self.session = aiohttp.ClientSession()
        await self.fetch_binance_open()
        
        # Start settlement checker task
        asyncio.create_task(self.check_settlements())
        
        while True:
            try:
                print(f"[Engine] Connecting to Binance Stream...")
                async with websockets.connect(
                    f"wss://stream.binance.com:9443/ws/{SYMBOL.lower()}@trade",
                    ping_interval=None, 
                    close_timeout=10
                ) as ws:
                    print(f"Refined Engine v3 (Non-Blocking) | MaxSize: ${ORDER_SIZE_USD}")
                    print("-" * 115)
                    
                    async for msg in ws:
                        data = json.loads(msg)
                        self.binance_now = float(data['p'])
                        trade_ts = data['T'] / 1000
                        
                        if time.time() - self.last_fliq_update > 4:
                            self.current_market = await self.fetch_active_market()
                            self.last_fliq_update = time.time()

                        if not self.current_market:
                            continue

                        end_ts = self.current_market["blockchainMetadata"]["questionEndTime"]
                        seconds_to_settlement = end_ts - trade_ts
                        price_delta = self.binance_now - self.binance_open
                        
                        time_to_cutoff = seconds_to_settlement - ESTIMATED_CUTOFF_SECONDS
                        in_critical_window = 0 < time_to_cutoff < 45
                        
                        signal, fill, post, depth, edge = "WAIT", 0.5, 0.5, 0.0, 0.0
                        status = "WATCHING"

                        if in_critical_window:
                            status = "CRITICAL"
                            target_id = None
                            if price_delta > MIN_PRICE_MOVE_BTC:
                                target_id = self.current_market["yesTokenMarketId"]
                                signal_type = "BUY_YES"
                            elif price_delta < -MIN_PRICE_MOVE_BTC:
                                target_id = self.current_market["noTokenMarketId"]
                                signal_type = "BUY_NO"
                            
                            if target_id:
                                fill, post, depth = await self.get_market_metrics(target_id, ORDER_SIZE_USD)
                                edge = 1.0 - fill
                                if edge > PROB_THRESHOLD:
                                    signal = signal_type
                                    self.log_signal(self.current_market["questionId"], seconds_to_settlement, price_delta, fill, post, depth, signal, edge)
                        elif time_to_cutoff <= 0:
                            status = "FROZEN"
                        else:
                            status = f"T-{int(time_to_cutoff)}s"

                        self.write_live_state(status, fill, post, depth, edge, signal, price_delta, end_ts)

                        print(f"\r[{status:8s}] Δ:{price_delta:+6.1f} | VWAP:{fill:.3f} Post:{post:.3f} Depth:${depth:5.1f} | Edge:{edge:.2f} | SIG:{signal:8s}   ", end="", flush=True)

            except Exception as e:
                print(f"\n[Engine] Connection Error: {e}. Reconnecting in 5s...")
                await asyncio.sleep(5)
        
        await self.session.close()

if __name__ == "__main__":
    engine = DecisionEngineV1()
    try:
        asyncio.run(engine.run())
    except KeyboardInterrupt:
        print("\nEngine stopped.")
