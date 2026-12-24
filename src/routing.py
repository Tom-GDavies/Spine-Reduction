"""Choose a path for each flow: ECMP over the spines, or a THz link.

A path is a list of nodes, e.g. ["leaf0", "spine2", "leaf5"] or ["leaf0", "leaf5"].

The simulator shares bandwidth per *link resource*, not per graph edge, because the two
kinds of link handle direction differently:
    - wired links are full-duplex: each direction has the full capacity, so
      leaf0 -> spine2 and spine2 -> leaf0 are separate resources
    - THz links are half-duplex: both directions share one capacity, so
      leaf0 -> leaf5 and leaf5 -> leaf0 are the same resource

path_links turns a path into the resources it uses; link_capacity_bps gives each one's
capacity.
"""

from topology import spines


def route(graph, src_rack, dst_rack, flow_id):
    """Return the path for a flow from src_rack to dst_rack.

    Uses the direct THz link if one is up between the two racks; otherwise goes via a
    spine chosen by ECMP.
    """
    # TODO: if graph.has_edge(src_rack, dst_rack) and that edge's type is "thz",
    #       return [src_rack, dst_rack].
    #       Otherwise pick a spine with ecmp_spine and return [src_rack, spine, dst_rack].
    pass


def ecmp_spine(graph, flow_id):
    """Pick the spine for a flow, spreading flows evenly over the spines.

    Real ECMP hashes each flow's addresses, so a flow always uses the same spine while
    different flows spread out. Using flow_id does the same here.
    """
    # TODO: spines(graph)[flow_id % number of spines].
    #       Don't use Python's hash() on strings: it changes between runs, so results
    #       wouldn't be repeatable.
    pass


def path_links(graph, path):
    """Return the link resources a path uses, as a list of ids.

    Wired hop u -> v:  ("wired", u, v)          (direction matters: full-duplex)
    THz hop u - v:     ("thz", a, b) with a, b sorted  (shared both ways: half-duplex)
    """
    # TODO: go through consecutive pairs of nodes in the path (zip(path, path[1:])),
    #       look up each edge's "type" in the graph and build the id as above.
    #       Sorting the THz pair (tuple(sorted((u, v)))) makes both directions give
    #       the same id.
    pass


def link_capacity_bps(graph, link):
    """Return the capacity of a link resource in bits per second."""
    # TODO: link is (type, u, v); the edge's capacity_gbps is in the graph.
    #       Convert: Gbps * 1e9.
    pass
