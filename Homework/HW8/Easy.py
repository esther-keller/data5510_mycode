''' --------Instructions--------
Write a Python function that takes a NetworkX graph as input and returns the 
number of nodes in the graph.'''

import networkx as nx
G = nx.Graph() # create a graph object

# Add edges (it's the shape of a christmas tree...kinda)
G.add_edge("Top", "Left1")
G.add_edge("Top", "Right1")

G.add_edge("Left1", "Left2")
G.add_edge("Left1", "Center")
G.add_edge("Right1", "Center")
G.add_edge("Right1", "Right2")

G.add_edge("Center", "Trunk")

#make sure that a Graph was made
#print(G.nodes())
#print(G.edges())

def count_nodes(G): # define the function
    result = G.number_of_nodes() #get number of nodes from G
    return result
print('Number of NODES in graph G:', count_nodes(G)) #test the function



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


 G.number_of_nodes() = returns the count of nodes in the graph
 G.nodes() = returns a list of nodes in the graph
 G.degree(A) = returns the degree of node A
 G.degree(B) = returns the degree of node B
'''