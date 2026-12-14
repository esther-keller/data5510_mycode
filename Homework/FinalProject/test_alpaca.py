import os
from pathlib import Path
from dotenv import load_dotenv

# Find the .env file
env_path = Path(__file__).resolve().parent / ".env"

# Check whether the file exists
print("ENV file exists:", env_path.is_file())

# Load the file
loaded = load_dotenv(dotenv_path=env_path)

print("ENV file loaded:", loaded)

# Check the credentials without displaying them
api_key = os.getenv("ALPACA_API_KEY")
secret_key = os.getenv("ALPACA_SECRET_KEY")

print("API Key Found:", bool(api_key))
print("Secret Key Found:", bool(secret_key))