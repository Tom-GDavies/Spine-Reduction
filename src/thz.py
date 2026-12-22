"""THz overlay: which racks get wireless links, their range and bandwidth.

Adds wireless rack-to-rack links on top of the leaf-spine graph from topology.py:
    - each leaf (rack) has an (x, y, z) position in metres
    - two racks can get a THz link if they are within range
    - each rack has a limited number of THz radios, so it can only have a few THz links
    - THz links are edges with type="thz" and a "capacity_gbps" attribute

The links are reselected while the simulation runs: on a fixed interval and on events
such as a job starting. simulator.py decides *when* to reconfigure; this module only
decides *which* links to build, given the current traffic demand.

    overlay = ThzOverlay(graph, config)                   # once, at startup
    added, removed = overlay.reconfigure(graph, demand)   # every reselection

demand is a dict mapping a rack pair (rack_a, rack_b) to traffic (e.g. bytes) for the
period being optimised: the last time window, or the traffic of a job that just started.
"""

import itertools
import math
from collections import Counter

import networkx as nx

from topology import leaves

LINK_SELECTION = ("shortest", "traffic")


class ThzOverlay:
    """Keeps the THz settings, the candidate links and the links that are currently up."""

    def __init__(self, graph, config):
        """Read the "thz" section of a config and compute the candidate links once.

        Candidates depend only on rack positions and range, which don't change during a
        run, so they are not recomputed on every reconfiguration.
        """
        thz = config["thz"]

        self.range_max = thz["range_max"]
        self.link_gbps = thz["link_gbps"]
        self.radios_per_rack = thz["radios_per_rack"]
        self.link_selection = thz["link_selection"]

        if self.link_selection not in LINK_SELECTION:
            raise ValueError(f"Unknown link selection method: {self.link_selection!r}")

        self.candidates = candidate_links(graph, self.range_max)

        self.links = set()

    def reconfigure(self, graph, demand=None):
        """Select the best links for this demand and update the graph to match.

        Returns (added, removed): the links that came up and went down, so the simulator
        can reroute only the flows that were using a removed link.
        """

        if self.link_selection == "shortest" or not demand:
            new_links = select_links_shortest(self.candidates, self.radios_per_rack)
        else:
            new_links = select_links_by_demand(self.candidates, demand, self.radios_per_rack)

        updates = apply_links(graph, self.links, new_links, self.link_gbps)

        self.links = new_links

        return updates

    def current_links(self):
        """Return the set of THz links that are currently up."""
        return self.links.copy()


def distance(graph, rack_a, rack_b):
    """Return the 3D distance in metres between two racks."""

    return math.dist(graph.nodes[rack_a]["pos"], graph.nodes[rack_b]["pos"])


def candidate_links(graph, range_max):
    """Return every pair of racks within THz range, as (rack_a, rack_b, distance_m) tuples."""

    candidates = []

    for rack_a, rack_b in itertools.combinations(leaves(graph), 2):
        d = distance(graph, rack_a, rack_b)
        if d <= range_max:
            candidates.append((rack_a, rack_b, d))

    return candidates


def select_links_shortest(candidates, radios_per_rack):
    """Choose links shortest-first, using at most radios_per_rack per rack.

    Used when there is no traffic demand to optimise for.
    Returns a set of (rack_a, rack_b) pairs.
    """
    sorted_candidates = sorted(candidates, key=lambda t: t[2])

    used = Counter()
    selected = set()

    for rack_a, rack_b, *_ in sorted_candidates:
        if used[rack_a] < radios_per_rack and used[rack_b] < radios_per_rack:
            selected.add((rack_a, rack_b))
            used[rack_a] += 1
            used[rack_b] += 1

    return selected


def select_links_by_demand(candidates, demand, radios_per_rack):
    """Choose the links that carry the most demand, using at most radios_per_rack per rack.

    The weight of a candidate link is the traffic between its two racks, in both
    directions: demand[(a, b)] + demand[(b, a)].
    Returns a set of (rack_a, rack_b) pairs.
    """
    # TODO: skip candidates with zero demand.
    #       radios_per_rack == 1: this is a maximum-weight matching. Build an nx.Graph
    #       of the candidates with weight = demand, and nx.max_weight_matching(g)
    #       returns the optimal set of links.
    #       radios_per_rack > 1: this is a b-matching, which networkx doesn't solve.
    #       Use the same greedy method as select_links_shortest, but sort by demand
    #       (highest first) instead of distance.
    pass


def apply_links(graph, old_links, new_links, link_gbps):
    """Update the graph from old_links to new_links and return (added, removed).

    Links in both sets are left alone. Added links are edges with type="thz" and
    capacity_gbps=link_gbps.
    """
    added = new_links - old_links
    removed = old_links - new_links

    for rack_a, rack_b in removed:
        graph.remove_edge(rack_a, rack_b)

    for rack_a, rack_b in added:
        graph.add_edge(rack_a, rack_b, type="thz", capacity_gbps=link_gbps)

    return (added, removed)


def thz_links(graph):
    """Return the list of THz links in the graph."""

    return [(rack_a, rack_b) for rack_a, rack_b, t in graph.edges(data="type") if t == "thz"]
