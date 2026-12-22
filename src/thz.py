"""THz overlay: which racks get wireless links, their range and bandwidth.

Adds wireless rack-to-rack links on top of the leaf-spine graph from topology.py:
    - each leaf (rack) has an (x, y, z) position in metres
    - two racks can get a THz link if they are within range
    - each rack has a limited number of THz radios, so it can only have a few THz links
    - THz links are edges with type="thz" and a "capacity_gbps" attribute
"""

import math


def add_thz_overlay(graph, config):
    """Add THz links to the graph using the "thz" sections of a config."""
    # TODO: read the THz settings from config["thz"], then call the functions below
    pass


def distance(graph, rack_a, rack_b):
    """Return the 3D distance in metres between two racks."""
    # TODO: math.dist works on (x, y, z) tuples
    pass


def candidate_links(graph, range_m):
    """Return every pair of racks that are within THz range of each other."""
    # TODO
    pass


def select_links(candidates, radios_per_rack):
    """Choose which candidate links to build, using at most radios_per_rack per rack."""
    # TODO: decide on a rule, e.g. shortest links first
    pass


def add_thz_links(graph, links, link_gbps):
    """Add the chosen THz links to the graph as edges with type="thz"."""
    # TODO
    pass


def thz_links(graph):
    """Return the list of THz links in the graph."""
    # TODO
    pass
