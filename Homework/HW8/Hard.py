''' --------Instructions-------- 
 Write a Python function that takes a NetworkX graph as input and 
 returns the number of nodes in the graph that have a degree 
 greater than 5'''

import networkx as nx
G = nx.Graph() # create a graph object

# Add edges
G.add_edge("A", "B")
G.add_edge("A", "C")
G.add_edge("A", "D")
G.add_edge("A", "E")
G.add_edge("A", "F")
G.add_edge("A", "G")

G.add_edge("B", "C")
G.add_edge("B", "D")
G.add_edge("B", "E")
G.add_edge("B", "F")
G.add_edge("B", "G")

G.add_edge("C", "D")
G.add_edge("C", "E")
G.add_edge("C", "F")
G.add_edge("C", "G")

G.add_edge("D", "E")
G.add_edge("D", "F")
G.add_edge("D", "G")

#make sure that a Graph was made
#print(G.nodes())
#print(G.edges())

def count_degree_nodes(G): # define the function
    counter = 0
    for node in G.nodes():
        if G.degree(node) > 5:
            counter += 1
        else:
            pass
    return counter #without this it will return None

print('Number of NODES in graph G with degree greater than 5:', count_degree_nodes(G)) #test the function





''' --------Notes--------
NetworkX = Python library for creating, manipulating, etc. graphs
Node (vertex) = the things being represented
Edges = the connections between those things
Degrees = the number of edges connected to a node
Function= a reusable piece of code that takes input and returns output 
    Ex: f(x) = x^2, f(3) = 9

Ex: alice is friends with bob
alice is friends with carol
bob is friends with carol

nodes = alice, bob, carol
edges = (alice, bob), (alice,carol), (bob,carol)
degrees: alice = 2, bob = 2, carol = 2

Undirected graph: you could do (bob, alice) instead of (alice, bob) and it would 
be the same edge
Directed graph: the order matters. (alice, bob) is not the same as (bob, alice)

Undirected graph: degrees are the same whether you count the edges going in or out of a node
Directed graph: degrees are different depending on whether you count the edges going in or
 out of a node. The degree of a node is the sum of its in-degree and out-degree. 
 The in-degree is the number of edges coming into the node, while the out-degree is edges 
 going out of the node.
'''