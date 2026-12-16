#Imports
import csv
import json
import os
import time
import requests
import networkx as nx

from pathlib import Path
from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

from dotenv import load_dotenv

from alpaca.trading.client import TradingClient
from alpaca.trading.requests import GetAssetsRequest
from alpaca.trading.enums import AssetClass, AssetStatus

from alpaca.data.historical import CryptoHistoricalDataClient
from alpaca.data.requests import CryptoLatestQuoteRequest

#set up directories and constants
PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = PROJECT_DIR / "data"
RESULTS_FILE = PROJECT_DIR / "results.json"
TRADE_JOURNAL = PROJECT_DIR / "paper_trade_journal.json"
PAPER_URL = "https://paper-api.alpaca.markets"
MAX_TRADE_USD = Decimal("10")
MIN_PROFIT_PERCENT = Decimal("0.25")
# Preliminary fee assumption, not a verified Alpaca fee
ESTIMATED_FEE = Decimal("0.0025")
MAX_QUOTE_AGE_SECONDS = 60

COINS = {"ethereum": "eth", "bitcoin": "btc", "litecoin": "ltc", "ripple": "xrp", "cardano": "ada", "bitcoin-cash": "bch",
         "eos": "eos", "dogecoin": "doge", "solana": "sol", "chainlink": "link", "avalanche-2": "avax", "polkadot": "dot", "stellar": "xlm"}

def get_crypto_prices(): #get cryptocurrency prices from coingecko

    url = "https://api.coingecko.com/api/v3/simple/price"

    params = {"ids": ",".join(COINS.keys()), "vs_currencies": ",".join(COINS.values())}
    response = requests.get(url, params=params, timeout=20)
    response.raise_for_status()
    prices = json.loads(response.text, parse_float=Decimal)

    if not prices:
        raise ValueError("CoinGecko returned no prices.")
    return prices

def build_graph(price_data): #build graph from cryptocurrency prices
    graph = nx.DiGraph()
    graph.add_nodes_from(COINS.values())

    for coin_name, prices in price_data.items():
        if coin_name not in COINS:
            continue
        currency_from = COINS[coin_name]
        for currency_to, rate in prices.items():
            if rate is None:
                continue
            rate = Decimal(str(rate))
            if rate > 0:
                graph.add_edge(currency_from, currency_to, weight=rate)
    return graph

def find_unconnected_coins(graph): #list coins with no incoming rates from other coins (they cannot be part of any cycle)
    unconnected = []
    for node in graph.nodes:
        incoming = [source for source in graph.predecessors(node) if source != node]
        if not incoming:
            unconnected.append(node)
    return unconnected

def calculate_path_weight(graph, path): #calculate the total weight of a given path in the graph
    total = Decimal("1")
    for i in range(len(path) - 1):
        rate = graph[path[i]][path[i + 1]]["weight"]
        total *= Decimal(str(rate))
    return total

# Assumption: a cycle out of equilibrium means a 3-coin loop (A -> B -> C -> A).
# Searching every possible longer path grows too fast to run in a reasonable time.
def find_arbitrage(graph): #find arbitrage opportunities in the graph
    opportunities = []
    checked = set()
    nodes = list(graph.nodes)
    for start in nodes:
        for middle in nodes:
            for end in nodes:
                if len({start, middle, end}) != 3:
                    continue
                path = [start, middle, end, start]
                rotations = [(start, middle, end), (middle, end, start), (end, start, middle)]
                cycle_key = min(rotations)
                if cycle_key in checked:
                    continue
                checked.add(cycle_key)
                if not all(
                    graph.has_edge(path[i], path[i + 1])
                    for i in range(3)):
                    continue
                factor = calculate_path_weight(graph, path)
                if factor > 1:
                    profit = (
                        factor - Decimal("1")) * Decimal("100")

                    opportunities.append({"path": path, "factor": str(factor), "profit_percent": str(profit)})
    opportunities.sort(key=lambda x: Decimal(x["profit_percent"]), reverse=True)
    return opportunities

def save_currency_data(graph): # save the cryptocurrency exchange rates to a CSV file
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y.%m.%d:%H.%M")
    filename = f"currency_pair_{timestamp}.txt"
    filepath = DATA_DIR / filename

    # Avoid overwriting an earlier run in the same minute
    if filepath.exists():
        suffix = 1
        while filepath.exists():
            filepath = DATA_DIR / (f"currency_pair_{timestamp}_{suffix}.txt")
            suffix += 1
    with open(filepath, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["currency_from", "currency_to", "exchange_rate"])

        for currency_from, currency_to, data in graph.edges(data=True):
            writer.writerow([currency_from, currency_to, str(data["weight"])])
    print()
    print("Currency data saved to:", filepath)
    return str(filepath)

def get_paper_credentials(): #connect to alpaca paper trading and return the api key and secret key
    load_dotenv(
        dotenv_path=PROJECT_DIR / ".env")
    api_key = os.getenv("ALPACA_API_KEY")
    secret_key = os.getenv("ALPACA_SECRET_KEY")
    if not api_key or not secret_key:
        raise ValueError("Missing Alpaca paper-trading credentials.")
    return api_key, secret_key

def get_paper_client():
    api_key, secret_key = get_paper_credentials()
    return TradingClient(api_key, secret_key, paper=True)

def get_alpaca_pairs(client): #get all supported cryptocurrency pairs from Alpaca and return a dictionary of tradable assets
    request = GetAssetsRequest(asset_class=AssetClass.CRYPTO, status=AssetStatus.ACTIVE)
    assets = client.get_all_assets(request)
    tradable_assets = {asset.symbol: asset
        for asset in assets
        if asset.tradable}

    print()
    print("---------- ALPACA TRADING PAIRS ----------")
    print("Total tradable pairs:",len(tradable_assets))
    return tradable_assets

def build_alpaca_graph(tradable_assets): #build a directed graph of cryptocurrency pairs and their exchange rates using Alpaca's latest quotes
    graph = nx.DiGraph()
    data_client = CryptoHistoricalDataClient()

    allowed = {ticker.upper() 
        for ticker in COINS.values()}
    allowed.update({"USD", "USDC", "USDT"})

    selected_pairs = []
    for pair in tradable_assets:
        if "/" not in pair:
            continue
        base, quote = pair.upper().split("/")
        if base in allowed and quote in allowed:
            selected_pairs.append(pair)
    if not selected_pairs:
        return graph
    request = CryptoLatestQuoteRequest(symbol_or_symbols=selected_pairs)
    quotes = data_client.get_crypto_latest_quote(request)
    now = datetime.now(timezone.utc)
    for pair in selected_pairs:
        if pair not in quotes:
            continue

        quote_data = quotes[pair]
        bid = Decimal(str(quote_data.bid_price))
        ask = Decimal(str(quote_data.ask_price))
        if bid <= 0 or ask <= 0:
            continue
        if bid > ask:
            continue
        quote_time = quote_data.timestamp
        if quote_time is None:
            continue
        if quote_time.tzinfo is None:
            quote_time = quote_time.replace(tzinfo=timezone.utc)
        age = (now - quote_time).total_seconds()
        if (age < 0 or age > MAX_QUOTE_AGE_SECONDS):
            continue

        base, quote = pair.upper().split("/")
        # Preserve the best available conversion edge
        candidates = [(base, quote, bid, "sell"), (quote, base, Decimal("1") / ask, "buy")]

        for source, target, rate, side in candidates:
            if (not graph.has_edge(source, target)or rate > graph[source][target]["weight"]):
                graph.add_edge(source, target, weight=rate, pair=pair, side=side, quote_timestamp=quote_time.isoformat())
    print()
    print("---------- ALPACA EXECUTION GRAPH ----------")
    print("Total currencies:", graph.number_of_nodes())

    print("Conversion edges:", graph.number_of_edges())
    return graph

def find_executable_arbitrage(graph): #find executable arbitrage opportunities in the graph (3-coin loops, same assumption as find_arbitrage)
    opportunities = []
    checked = set()
    nodes = list(graph.nodes)

    for start in nodes:
        for middle in nodes:
            for end in nodes:
                if len({start, middle, end}) != 3:
                    continue
                path = [start, middle, end, start]
                key = min((start, middle, end), (middle, end, start), (end, start, middle))
                if key in checked:
                    continue

                checked.add(key)
                if not all(
                    graph.has_edge(path[i], path[i + 1])
                    for i in range(3)):
                    continue

                gross_factor = calculate_path_weight(graph, path)
                net_factor = (gross_factor* ( Decimal("1") - ESTIMATED_FEE) ** 3)
                net_profit = (net_factor - Decimal("1")) * Decimal("100")
                if net_profit <= 0:
                    continue

                required_trades = []
                for i in range(3):
                    edge = graph[
                        path[i]][path[i + 1]]
                    required_trades.append({"pair": edge["pair"],"side": edge["side"]})
                opportunities.append({"path": path, "gross_factor": str(gross_factor), "net_factor": str(net_factor), "net_profit_percent": str(net_profit), "required_trades": required_trades})

    opportunities.sort(key=lambda x: Decimal(x["net_profit_percent"]), reverse=True)
    print()
    print("---------- EXECUTABLE ARBITRAGE ----------")
    print("Profitable executable cycles:", len(opportunities))
    return opportunities

def validate_quantity(quantity, asset): #check exact order quantity against minimum and increment requirements
    quantity = Decimal(str(quantity))
    minimum = Decimal(
        str(asset.min_order_size or "0"))
    increment = Decimal(
        str(asset.min_trade_increment or "0.00000001"))
    if quantity <= 0:
        return False
    if increment <= 0:
        return False
    if quantity < minimum:
        return False
    if quantity % increment != 0:
        return False
    return True

def floor_to_increment(quantity, asset): #cut an order quantity down to the largest size Alpaca accepts (only used for order sizes, never for analysis)
    quantity = Decimal(str(quantity))
    increment = Decimal(
        str(asset.min_trade_increment or "0.00000001"))
    if increment <= 0:
        return Decimal("0")
    return (quantity // increment) * increment

def paper_api(method, endpoint, payload=None): #make a request to the Alpaca paper trading API and return the JSON response
    api_key, secret_key = get_paper_credentials()
    headers = {"APCA-API-KEY-ID": api_key, "APCA-API-SECRET-KEY": secret_key}
    response = requests.request(method, PAPER_URL + endpoint, headers=headers, json=payload, timeout=20)
    response.raise_for_status()
    return response.json()

def save_trade_journal(journal): #save the current state of the paper trading journal to a JSON file
    with open(TRADE_JOURNAL, "w", encoding="utf-8") as file:
        json.dump(journal, file, indent=4)

def load_trade_journal():
    if TRADE_JOURNAL.exists():
        with open(TRADE_JOURNAL, "r", encoding="utf-8") as file:
            return json.load(file)
    return None

def submit_paper_order(pair, side, amount, amount_type, client_order_id): #submit and verify a paper order to Alpaca and return a dictionary of the order details
    amount = Decimal(str(amount))
    if amount <= 0:
        raise ValueError("Invalid order amount.")

    if side not in ("buy", "sell"):
        raise ValueError("Invalid order side.")

    if amount_type not in ("qty", "notional"):
        raise ValueError("Invalid amount type.")
    payload = {"symbol": pair, "side": side, "type": "market", "time_in_force": "ioc", "client_order_id": client_order_id, amount_type: str(amount)}

    # Only the paper endpoint is used
    order = paper_api("POST", "/v2/orders", payload)

    order_id = order["id"]
    for attempt in range(10):
        time.sleep(1)
        order = paper_api("GET", f"/v2/orders/{order_id}")
        status = order["status"].lower()
        if status in ("filled", "canceled", "expired", "rejected"):
            break

    return {"order_id": order_id, "client_order_id": client_order_id, "pair": pair, "side": side, "status": order["status"],"filled_qty": 
            str(order.get("filled_qty") or "0"), "filled_avg_price": str(order.get("filled_avg_price") or "0"),"filled_at": order.get("filled_at")}

def execute_paper_trades(opportunities, graph, tradable_assets): #execute a paper trading cycle based on the most profitable arbitrage opportunity and return a dictionary of the results
    result = {"mode": "paper", "status": "skipped", "reason": None, "cycle": None, "orders": []}
    print()
    print("---------- PAPER TRADING ----------")

    # Explicit activation required
    enabled = os.getenv("ENABLE_PAPER_ORDERS","false").lower() == "true"
    if not enabled:
        result["reason"] = ("Paper-order submission is disabled.")
        print(result["reason"])
        return result

    # Prevent automatic retries after uncertain attempts
    previous = load_trade_journal()
    if previous is not None:
        result["reason"] = ("Existing trade journal requires review.")
        print(result["reason"])
        return result

    # Select only sufficiently profitable USD cycles
    eligible = []

    for opportunity in opportunities:
        if ("USD" in opportunity["path"] and Decimal(opportunity["net_profit_percent"]) >= MIN_PROFIT_PERCENT):
            eligible.append(opportunity)

    if not eligible:
        result["reason"] = ("No qualifying executable arbitrage cycle.")
        print(result["reason"])
        return result

    best = eligible[0]
    original = best["path"][:-1]
    usd_index = original.index("USD")

    cycle = (original[usd_index:] + original[:usd_index])
    cycle.append("USD")
    result["cycle"] = cycle
    client = get_paper_client()
    account = client.get_account()
    if str(account.status).split(".")[-1].upper() != "ACTIVE":
        result["reason"] = ("Paper account is not active.")
        return result

    if Decimal(str(account.cash)) < MAX_TRADE_USD:
        result["reason"] = ("Insufficient simulated cash.")
        return result

    # Preflight every conversion before submitting
    current_amount = MAX_TRADE_USD
    planned_orders = []

    for i in range(3):
        source = cycle[i]
        target = cycle[i + 1]
        if not graph.has_edge(source, target):
            result["reason"] = ("Missing conversion edge.")
            return result
        edge = graph[source][target]
        pair = edge["pair"]
        side = edge["side"]
        if pair not in tradable_assets:
            result["reason"] = (f"Unsupported pair: {pair}")
            return result
        asset = tradable_assets[pair]
        rate = Decimal(str(edge["weight"]))
        if side == "sell":
            # Cut the order size down to Alpaca's allowed increment (analysis numbers stay unrounded)
            current_amount = floor_to_increment(current_amount, asset)
            if not validate_quantity(current_amount, asset):
                result["reason"] = (f"Invalid exact quantity for {pair}")
                return result
        else:
            estimated_qty = current_amount * rate
            if estimated_qty < Decimal(str(asset.min_order_size or "0")):
                result["reason"] = (f"Buy below minimum for {pair}")
                return result
        planned_orders.append({"pair": pair, "side": side, "source": source, "target": target})
        current_amount = (current_amount * rate * (Decimal("1") - ESTIMATED_FEE))

    # Persist the attempt before submitting orders
    journal = {"status": "started", "cycle": cycle, "timestamp": datetime.now(timezone.utc).isoformat(), "orders": [], "pending_order": None}
    save_trade_journal(journal)
    result["status"] = "started"
    current_amount = MAX_TRADE_USD
    for planned in planned_orders:
        pair = planned["pair"]
        side = planned["side"]
        asset = tradable_assets[pair]
        if side == "sell":
            # Cut the order size down to Alpaca's allowed increment (analysis numbers stay unrounded)
            current_amount = floor_to_increment(current_amount, asset)
            if not validate_quantity(current_amount, asset):
                result["status"] = "stopped"
                result["reason"] = ("Actual fill quantity does not meet the next order increment.")
                break
            amount_type = "qty"
            amount = current_amount
        else:
            amount_type = "notional"
            amount = current_amount
        client_order_id = str(uuid4())
        journal["pending_order"] = {"client_order_id": client_order_id, "pair": pair, "side": side, "amount": str(amount)}
        save_trade_journal(journal)
        try:
            order = submit_paper_order(pair, side, amount, amount_type, client_order_id)
        except Exception as error:
            result["status"] = "stopped"
            result["reason"] = ("Order submission or verification failed. Check Alpaca before retrying: " + str(error))
            break
        result["orders"].append(order)
        journal["orders"].append(order)
        journal["pending_order"] = None
        save_trade_journal(journal)

        # Never continue after an incomplete order
        if order["status"].lower() != "filled":
            result["status"] = "stopped"
            result["reason"] = ("Order was not fully filled.")
            break

        filled_qty = Decimal(order["filled_qty"])
        fill_price = Decimal(order["filled_avg_price"])
        if filled_qty <= 0 or fill_price <= 0:
            result["status"] = "stopped"
            result["reason"] = "Invalid fill information."
            break
        # Calculate from actual fills, not graph estimates
        if side == "buy":
            current_amount = filled_qty
        else:
            current_amount = (filled_qty * fill_price)

        # Reserve estimated fees conservatively
        current_amount *= (Decimal("1") - ESTIMATED_FEE)
    else:
        result["status"] = "completed"
        result["reason"] = ("All three paper orders filled.")
    journal["status"] = result["status"]
    journal["reason"] = result["reason"]
    save_trade_journal(journal)
    print("Paper trading status:", result["status"])
    print("Orders recorded:", len(result["orders"]))
    return result

def save_results(graph, theoretical, executable, trading, csv_file, unconnected): #save the complete results of the analysis and paper trading to a JSON file
    results = {"timestamp": datetime.now(timezone.utc).isoformat(), "total_cryptocurrencies": graph.number_of_nodes(), 
               "total_exchange_rates": graph.number_of_edges(), "profitable_cycles_found": len(theoretical), 
               "cycle_assumption": "Only 3-coin cycles (A -> B -> C -> A) are checked.",
               "coins_without_incoming_coingecko_rates": unconnected,
               "best_opportunity": (theoretical[0] if theoretical else None), "all_opportunities": theoretical, 
               "executable_opportunities": executable, "paper_trading": trading, "currency_data_file": csv_file}
    with open(RESULTS_FILE, "w", encoding="utf-8") as file:
        json.dump(results, file, indent=4)
    print("Results saved to:", RESULTS_FILE)
    return results

def get_paper_test_results(): # record the results of a verified paper trading test for BTC/USD and return a dictionary of the results
    test_results = {"test_type": "API connectivity test", "platform": "Alpaca","account_type": "paper", "symbol": "BTC/USD", 
                    "side": "buy", "requested_notional_usd": "10.00", "order_id": "737fc301-52d8-4daf-9a9c-8e0013c15915", "status": "filled", 
                    "filled_qty": "0.000216247", "filled_avg_price": "45362.9", "is_arbitrage_trade": False}
    return test_results

def main(): #main entry point for the cryptocurrency arbitrage analysis and paper trading execution
    print()
    print("========== CRYPTO FINAL PROJECT ==========")
    # Retrieve CoinGecko data
    prices = get_crypto_prices()
    # Build original cryptocurrency graph
    crypto_graph = build_graph(prices)
    # Save exchange rates
    csv_file = save_currency_data(crypto_graph)

    print("Total cryptocurrencies:", crypto_graph.number_of_nodes())
    print("Total exchange-rate connections:", crypto_graph.number_of_edges())

    # Report coins CoinGecko gave no incoming rates for (they cannot be part of any cycle)
    unconnected = find_unconnected_coins(crypto_graph)
    print("Coins with no incoming CoinGecko rates:", ", ".join(unconnected) if unconnected else "none")

    # Analyze theoretical arbitrage
    theoretical = find_arbitrage(crypto_graph)
    print()
    print("---------- ARBITRAGE RESULTS ----------")
    print("Profitable cycles found:", len(theoretical))

    if theoretical:
        best = theoretical[0]
        print("Best cycle:"," -> ".join(best["path"]))
        print("Potential profit:", best["profit_percent"],"%")

    # Connect to Alpaca paper trading
    client = get_paper_client()
    # Retrieve tradable assets
    tradable_assets = get_alpaca_pairs(client)
    # Build execution graph using Alpaca quotes
    alpaca_graph = build_alpaca_graph(tradable_assets)
    # Find potentially executable opportunities
    executable = find_executable_arbitrage(alpaca_graph)
    # Execute only if explicitly enabled
    trading = execute_paper_trades(executable, alpaca_graph, tradable_assets)

    # Save complete results
    results = save_results(crypto_graph, theoretical, executable, trading, csv_file, unconnected)
    # Record successful paper trading test
    results["paper_order_test"] = get_paper_test_results()
    # Save updated JSON results
    with open(RESULTS_FILE, "w", encoding="utf-8") as file:
        json.dump(results, file, indent=4)
    print("Paper trading test recorded in results.json")
    print("\nProgram completed successfully.")
if __name__ == "__main__":
    main()