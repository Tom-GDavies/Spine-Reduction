"""Build the leaf-spine network: racks, leaves, spines, links and capacities.

The network is a networkx graph:
    - nodes are switches, with a "type" attribute ("leaf" or "spine")
    - edges are links, with a "capacity_gbps" attribute
Each rack has one top-of-rack (leaf) switch.
"""

import networkx as nx


def build_topology(config):
    """Build the leaf-spine graph from the "topology" section of a config."""

    topo = config["topology"]

    network = nx.Graph()

    add_leaves(network, topo["num_racks"])

    add_spines(network, topo["num_spines"])

    connect_leaves_to_spines(network, topo["leaf_spine_link_gbps"])

    return network


def add_leaves(graph, num_racks):
    """Add one leaf (top-of-rack) switch per rack."""
    for i in range(num_racks):
        graph.add_node(f"leaf{i}", type="leaf")


def add_spines(graph, num_spines):
    """Add the spine switches."""
    for i in range(num_spines):
        graph.add_node(f"spine{i}", type="spine")


def connect_leaves_to_spines(graph, link_gbps):
    """Connect every leaf to every spine with a link of the given capacity."""
    for leaf in leaves(graph):
        for spine in spines(graph):
            graph.add_edge(leaf, spine, capacity_gbps=link_gbps)


def leaves(graph):
    """Return the list of leaf switches."""
    return [n for n, data in graph.nodes(data=True) if data["type"] == "leaf"]


def spines(graph):
    """Return the list of spine switches."""
    return [n for n, data in graph.nodes(data=True) if data["type"] == "spine"]
