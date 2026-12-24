"""Choose the paths for each flow: the wired network via a spine, plus the direct THz
link when there is one.

A path is a list of nodes, e.g. ["leaf0", "spine2", "leaf5"] or ["leaf0", "leaf5"].

Multipath routing
-----------------
Every flow has a wired path through a spine, chosen by ECMP. If a THz link is up
between the two racks, the flow also gets the THz path. Each path carries a *subflow*:
the simulator gives each subflow its own rate (max-min fair), and the flow's rate is the
sum of its subflows' rates. So the THz subflow takes whatever THz bandwidth is free, and
the wired subflow carries the rest. No priority logic is needed.

Link resources
--------------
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
    """Return the list of paths for a flow from src_rack to dst_rack.

    Always includes the wired path via the spine chosen by ECMP. If a THz link is up
    between the two racks, the THz path is included as well. The order is fixed:
    THz path first (when present), then the wired path.

    Examples:
        [["leaf0", "spine2", "leaf5"]]                    no THz link
        [["leaf0", "leaf5"], ["leaf0", "spine2", "leaf5"]]  THz link is up
    """

    spine = ecmp_spine(graph, flow_id)
    path = []

    if graph.has_edge(src_rack, dst_rack) and graph.edges[src_rack, dst_rack]["type"] == "thz":
        path.append([src_rack, dst_rack])

    path.append([src_rack, spine, dst_rack])

    return path


def ecmp_spine(graph, flow_id):
    """Pick the spine for a flow, spreading flows evenly over the spines.

    Real ECMP hashes each flow's addresses, so a flow always uses the same spine while
    different flows spread out. Using flow_id does the same here, and keeps runs
    repeatable (unlike Python's hash() on strings, which changes between runs).
    """
    spine_list = spines(graph)

    spine_ind = flow_id % len(spine_list)

    return spine_list[spine_ind]


def path_links(graph, path):
    """Return the link resources a path uses, as a list of ids.

    Wired hop a -> b:  ("wired", a, b)          (direction matters: full-duplex)
    THz hop a - b:     ("thz", x, y) with x, y sorted  (shared both ways: half-duplex)
    """
    links = []

    for a, b in zip(path, path[1:]):
        if graph.edges[a, b]["type"] == "wired":
            links.append(("wired", a, b))
        else:
            x, y = sorted((a, b))
            links.append(("thz", x, y))

    return links


def link_capacity_bps(graph, link):
    """Return the capacity of a link resource in bits per second.

    link is (type, a, b), as returned by path_links.
    """
    _, a, b = link

    rate_gbps = graph.edges[a, b]["capacity_gbps"]

    return rate_gbps * 1e9
