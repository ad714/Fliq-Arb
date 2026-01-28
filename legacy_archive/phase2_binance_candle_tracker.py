import asyncio
import json
import websockets
import requests
from datetime import datetime, timezone, timedelta

# Configuration
SYMBOL = "BTCUSDT"
INTERVAL_MINUTES = 5
BINANCE_WS_URL = f"wss://stream.binance.com:9443/ws/{SYMBOL.lower()}@trade"
BINANCE_REST_URL = "https://api.binance.com/api/v3/klines"

class BinanceCandleTracker:
    def __init__(self, symbol, interval_mins):
        self.symbol = symbol
        self.interval_mins = interval_mins
        self.open_price = None
        self.current_price = None
        self.candle_start_time = None
        self.candle_end_time = None

    def get_candle_boundaries(self, dt):
        """Calculate the start and end of the current candle based on interval."""
        minute = (dt.minute // self.interval_mins) * self.interval_mins
        start = dt.replace(minute=minute, second=0, microsecond=0)
        end = start + timedelta(minutes=self.interval_mins)
        return start, end

    def fetch_initial_state(self):
        """Fetch the open price of the current candle via REST."""
        params = {
            "symbol": self.symbol,
            "interval": f"{self.interval_mins}m",
            "limit": 1
        }
        resp = requests.get(BINANCE_REST_URL, params=params)
        resp.raise_for_status()
        data = resp.json()
        if data:
            # kline data: [open_time, open, high, low, close, volume, close_time, ...]
            self.candle_start_time = datetime.fromtimestamp(data[0][0] / 1000, tz=timezone.utc)
            self.open_price = float(data[0][1])
            self.candle_end_time = self.candle_start_time + timedelta(minutes=self.interval_mins)
            print(f"Initial State: {self.symbol} {self.interval_mins}m Candle")
            print(f"Open: {self.open_price} | Start: {self.candle_start_time.isoformat()}")

    async def handle_trade(self, data):
        trade_time = datetime.fromtimestamp(data['T'] / 1000, tz=timezone.utc)
        price = float(data['p'])
        self.current_price = price

        # Check if we've crossed into a new candle
        if self.candle_end_time and trade_time >= self.candle_end_time:
            print(f"\n--- New Candle Detected at {trade_time.strftime('%H:%M:%S')} ---")
            self.open_price = price
            self.candle_start_time, self.candle_end_time = self.get_candle_boundaries(trade_time)
        
        # Calculate stats
        delta = self.current_price - self.open_price if self.open_price else 0
        time_left = (self.candle_end_time - trade_time).total_seconds() if self.candle_end_time else 0
        
        direction = "GREEN" if delta >= 0 else "RED"
        
        print(
            f"\r[{trade_time.strftime('%H:%M:%S')}] "
            f"Price: {self.current_price:.2f} | "
            f"Open: {self.open_price:.2f} | "
            f"Delta: {delta:+.2f} ({direction}) | "
            f"Rem: {int(time_left)}s   ",
            end="", flush=True
        )

    async def start(self):
        self.fetch_initial_state()
        
        print(f"Connecting to Binance Stream: {BINANCE_WS_URL}")
        async with websockets.connect(BINANCE_WS_URL) as ws:
            while True:
                try:
                    message = await ws.recv()
                    data = json.loads(message)
                    await self.handle_trade(data)
                except Exception as e:
                    print(f"\nError: {e}")
                    await asyncio.sleep(5)
                    # Reconnect logic would go here in a production bot

if __name__ == "__main__":
    tracker = BinanceCandleTracker(SYMBOL, INTERVAL_MINUTES)
    try:
        asyncio.run(tracker.start())
    except KeyboardInterrupt:
        print("\nTracker stopped.")
