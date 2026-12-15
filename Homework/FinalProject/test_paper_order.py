#this is to test to figure out if my paper trading account is working correctly with the alpaca api. I will be using this to test my code before I run it on my live account.

import os
import time

from pathlib import Path
from decimal import Decimal
from dotenv import load_dotenv

from alpaca.trading.client import TradingClient
from alpaca.trading.requests import MarketOrderRequest
from alpaca.trading.enums import OrderSide, TimeInForce


# Load paper-trading credentials
env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=env_path)

api_key = os.getenv("ALPACA_API_KEY")
secret_key = os.getenv("ALPACA_SECRET_KEY")

if not api_key or not secret_key:
    raise ValueError("Missing Alpaca credentials.")


# Connect to paper trading
client = TradingClient(
    api_key,
    secret_key,
    paper=True
)


# Verify the account
account = client.get_account()

print("Account status:", account.status)
print("Available simulated cash:", account.cash)


# Confirm the trading pair is available
asset = client.get_asset("BTC/USD")

if not asset.tradable:
    raise ValueError("BTC/USD is not tradable.")


# Prepare a $10 simulated purchase
order_amount = Decimal("10.00")

order_request = MarketOrderRequest(
    symbol="BTC/USD",
    notional=float(order_amount),
    side=OrderSide.BUY,
    time_in_force=TimeInForce.IOC
)


# Submit the paper order
print("\nSubmitting $10 BTC paper order...")

order = client.submit_order(
    order_data=order_request
)

order_id = str(order.id)

print("Order ID:", order_id)


# Check order status
for attempt in range(10):

    time.sleep(1)

    order = client.get_order_by_id(order_id)

    status = str(order.status).split(".")[-1].lower()

    if status in (
        "filled",
        "canceled",
        "expired",
        "rejected"
    ):
        break


print("\n---------- PAPER ORDER RESULTS ----------")

print("Order status:", order.status)
print("Filled quantity:", order.filled_qty)
print("Average fill price:", order.filled_avg_price)

print("\nPaper-order test complete.")