import os
from pathlib import Path
from dotenv import load_dotenv
from alpaca.trading.client import TradingClient

# Load credentials
env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=env_path)

api_key = os.getenv("ALPACA_API_KEY")
secret_key = os.getenv("ALPACA_SECRET_KEY")

# Connect to paper trading
client = TradingClient(
    api_key,
    secret_key,
    paper=True
)

# Retrieve account information
account = client.get_account()

print("Connected to Alpaca Paper Trading!")
print("Account Status:", account.status)
print("Available Cash:", account.cash)
print("Buying Power:", account.buying_power)