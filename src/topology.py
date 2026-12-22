"""Build the leaf-spine network: racks, leaves, spines, links, capacities and positions.

The network is a networkx graph:
    - nodes are switches, with a "type" attribute ("leaf" or "spine"),
      leaves also have a "pos" attribute: (x, y, z) in meters
    - edges are links, with a "capacity_gbps" attribute
Each rack has one top-of-rack (leaf) switch.
"""

import networkx as nx
import pandas as pd


def build_topology(config):
    """Build the leaf-spine graph from the "topology" section of a config."""

    topo = config["topology"]
    network = nx.Graph()

    num_racks = topo["num_clusters"] * topo["racks_per_cluster"]

    add_leaves(network, num_racks)
    add_spines(network, topo["num_spines"])
    connect_leaves_to_spines(network, topo["leaf_spine_link_gbps"])
    load_rack_positions(network, topo["layout_file"])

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
            graph.add_edge(leaf, spine, type="wired", capacity_gbps=link_gbps)


def leaves(graph):
    """Return the list of leaf switches."""
    return [n for n, data in graph.nodes(data=True) if data["type"] == "leaf"]


def spines(graph):
    """Return the list of spine switches."""
    return [n for n, data in graph.nodes(data=True) if data["type"] == "spine"]


def load_rack_positions(graph, layout_file):
    """Loads the position (x,y,z) of each rack from the layout file"""

    df = pd.read_csv(layout_file)

    for row in df.itertuples(index=False):

        if row.rack not in graph:
            raise ValueError(f"Layout rack {row.rack!r} is not in the graph")

        graph.nodes[row.rack]["pos"] = (float(row.x), float(row.y), float(row.z))

    missing = [n for n in leaves(graph) if "pos" not in graph.nodes[n]]
    if missing:
        raise ValueError(f"{missing} has no position in {layout_file}")
