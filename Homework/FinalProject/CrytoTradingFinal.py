import requests
import networkx as nx


#pull exchange rates
# Pull cryptocurrency exchange rates
def get_crypto_prices():

    url = "https://api.coingecko.com/api/v3/simple/price"

    params = {
        "ids": (
            "ethereum,bitcoin,litecoin,ripple,"
            "cardano,bitcoin-cash,eos,"
            "dogecoin,solana,chainlink,avalanche-2,"
            "polkadot,stellar"
        ),
        "vs_currencies": (
            "eth,btc,ltc,xrp,ada,bch,eos,"
            "doge,sol,link,avax,dot,xlm"
        )
    }

    response = requests.get(url, params=params, timeout=20)
    response.raise_for_status()

    return response.json()


#build directed garph + weigh it
# Build directed graph and assign exchange-rate weights
def build_graph(price_data):

    id_to_ticker = {
        "ethereum": "eth",
        "bitcoin": "btc",
        "litecoin": "ltc",
        "ripple": "xrp",
        "cardano": "ada",
        "bitcoin-cash": "bch",
        "eos": "eos",
        "dogecoin": "doge",
        "solana": "sol",
        "chainlink": "link",
        "avalanche-2": "avax",
        "polkadot": "dot",
        "stellar": "xlm"
    }

    g = nx.DiGraph()

    # Add all 13 cryptocurrencies
    g.add_nodes_from(id_to_ticker.values())

    for coin_name, prices in price_data.items():

        if coin_name not in id_to_ticker:
            continue

        from_ticker = id_to_ticker[coin_name]

        for to_ticker, exchange_rate in prices.items():

            if exchange_rate is not None and exchange_rate > 0:

                g.add_edge(
                    from_ticker,
                    to_ticker,
                    weight=exchange_rate
                )

    return g


#calculate weight of path
def calculate_path_weight(g, path):
    total_weight = 1
    for i in range(len(path) - 1):
        edge_weight = g[path[i]][path[i + 1]]["weight"]
        total_weight *= edge_weight
    return total_weight


#find arbitrage opportunities
def find_arbitrage(g):
    smallest_factor = float("inf")
    greatest_factor = float("-inf")

    smallest_paths = None
    greatest_paths = None

    nodes = list(g.nodes)
    #search all paths btwn all pairs of nodes
    for start_coin in nodes:
        for end_coin in nodes:
            if start_coin == end_coin:
                continue
            print()
            print("-----------------------------------")
            print(f"---- PATHS FROM {start_coin} TO {end_coin} ----")
            print("-----------------------------------")

            forward_paths = list(nx.all_simple_paths(g,start_coin,end_coin))

            if len(forward_paths) == 0:
                print("No Paths Found")
                continue

            printed_any = False

            for forward_path in forward_paths:
                reverse_path = list(reversed(forward_path))
                try:
                    forward_weight = (calculate_path_weight(g,forward_path))
                    reverse_weight = (calculate_path_weight(g,reverse_path))
                    factor = forward_weight * reverse_weight

                    print(forward_path, forward_weight)
                    print(reverse_path, reverse_weight)
                    print(factor)

                    printed_any = True

                    if factor < smallest_factor:
                        smallest_factor = factor
                        smallest_paths = (forward_path,reverse_path)
                    if factor > greatest_factor:
                        greatest_factor = factor
                        greatest_paths = (forward_path,reverse_path)
                except KeyError:
                    continue

            if not printed_any:
                print("No More Valid Paths Found")
            print("----------------------------------- ")
            print("-- END OF PATHS --")
            print()

    print()
    print("-----------------------------------")
    print("          FINAL RESULTS")
    print("-----------------------------------")
    print()

    if smallest_paths is not None:
        print("Smallest Paths weight factor:",smallest_factor)
        print("Forward Path:",smallest_paths[0])
        print("Reverse Path:",smallest_paths[1])
        print()
    if greatest_paths is not None:
        print("Greatest Paths weight factor:",greatest_factor)
        print("Forward Path:",greatest_paths[0])
        print("Reverse Path:",greatest_paths[1])


#-------- start program --------
#-------- start program --------

prices = get_crypto_prices()

crypto_graph = build_graph(prices)

print("Cryptocurrencies:", list(crypto_graph.nodes))

print("Total cryptocurrencies:", crypto_graph.number_of_nodes())

print("Total exchange-rate connections:", crypto_graph.number_of_edges())

print("Cryptocurrencies returned by API:", list(prices.keys()))
