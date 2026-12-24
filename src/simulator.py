"""Discrete-event simulation: run the trace's dependency graph over the network.

The simulator plays out the GOAL trace in time order, with the network in the loop:

    - calc:  takes its duration
    - send:  starts a flow from the sender's rack to the receiver's rack. The flow shares
             bandwidth with the other flows on its links, so it takes longer when links
             are busy. The send finishes when the data has arrived (transfer + latency).
    - recv:  waits for its own requirements and its matching send, then finishes at once

Because later operations wait for transfers to finish, congestion delays the whole job.
The job time (when the last operation finishes) is the headline result: compare it
across numbers of spines, with and without THz, and against the ideal-network lower
bound from traces.compute_send_times.

Sends between two ranks on the same rack don't use the network: they finish at once.

Events
------
Everything that happens at a known future time goes on an event queue (heapq), ordered
by time:
    ("calc_done", op)         a calc finishes
    ("flows_check", version)  the earliest active flow should have finished
    ("delivered", op)         a send's data has arrived (flow done + latency)
    ("reconfigure", None)     time to reselect the THz links

Flows and subflows
------------------
A flow can use more than one path at once (see routing.py): always a wired path via a
spine, plus the direct THz link when one is up. Each path carries a Subflow with its own
rate. All of a flow's subflows draw from the flow's single remaining_bits, so the flow's
rate is the sum of its subflows' rates, and the flow finishes when remaining_bits reaches
0. This is how the THz bandwidth gets used fully with the wired network carrying the
rest.

Modelling assumption: subflows are not coupled. A flow with two subflows gets a fair
share on each of its paths, so it can get more total bandwidth than a wired-only flow
sharing the same spine (like multipath TCP without coupled congestion control).

Bandwidth sharing (flow-level model)
------------------------------------
Rates are recalculated with max-min fairness whenever a flow starts or finishes, or the
THz links change. Each subflow is one entry in the fairness calculation. Between those
moments rates are constant, so a flow's remaining bits fall in a straight line, and the
time the next flow finishes can be calculated. Only that one completion is kept on the
queue; when the rates change it is out of date, so each "flows_check" event carries a
version number and stale ones are ignored.
"""

import heapq
from collections import deque
from dataclasses import dataclass, field

from routing import link_capacity_bps, path_links, route
from traces import build_dependency_graph


@dataclass
class Subflow:
    """One path of a flow, with its own share of bandwidth."""

    path: list              # nodes, one entry of routing.route's result
    links: list             # link resources, from routing.path_links
    via_thz: bool           # True if this subflow uses a THz link
    rate_bps: float = 0.0


@dataclass
class Flow:
    """A transfer in progress, created when a send starts."""

    flow_id: int
    send_op: tuple          # (rank, label) of the send that started it
    src: str                # source rack
    dst: str                # destination rack
    size_bytes: int
    start_time: float       # seconds
    subflows: list          # Subflow for each path, from routing.route
    remaining_bits: float
    thz_bits: float = 0.0   # bits carried over THz so far

    @property
    def rate_bps(self):
        """Total rate of the flow: the sum of its subflows' rates."""
        pass


@dataclass
class FlowRecord:
    """What the metrics need about a finished flow."""

    flow_id: int
    src: str
    dst: str
    size_bytes: int
    start_time: float
    end_time: float
    thz_bits: float         # how much of the flow went over THz (0 to size_bytes * 8)


@dataclass
class Results:
    """Everything a run produces, for metrics.py."""

    job_time: float = 0.0
    flows: list = field(default_factory=list)            # FlowRecord for each flow
    link_bits: dict = field(default_factory=dict)        # {link resource: bits carried}
    reconfigurations: list = field(default_factory=list)  # (time, n_added, n_removed)


class Simulator:
    """Runs one trace on one network (with or without a THz overlay)."""

    def __init__(self, graph, trace, rank_to_rack, config, overlay=None):
        """Set up the state for one run.

        trace is (num_ranks, ops, deps) from traces.load_trace.
        overlay is a ThzOverlay, or None when THz is disabled.
        config gives time_unit_s (config["trace"]), latency_s and
        reconfig_interval_s (config["simulation"]).
        """
        pass

    def run(self):
        """Run the whole trace and return a Results."""
        pass

    # --- Events -------------------------------------------------------------------

    def _schedule(self, time, kind, payload=None):
        """Put an event on the queue."""
        pass

    def _on_calc_done(self, op):
        """A calc has finished."""
        pass

    def _on_delivered(self, send_op):
        """A send's data has arrived: the send is finished, which frees its recv."""
        pass

    def _on_flows_check(self, version):
        """The earliest flow should have finished, unless rates changed since.

        Finished flows are removed, recorded as FlowRecords, and their send is
        delivered latency_s later.
        """
        pass

    def _on_reconfigure(self, _payload):
        """Reselect the THz links for the current traffic.

        Afterwards every active flow is routed again, so a flow can gain a THz subflow
        (a new link to its destination) or lose one (its link was removed).
        """
        pass

    # --- Operations ---------------------------------------------------------------

    def _process_ready(self):
        """Start every op in self.ready."""
        pass

    def _finish_op(self, op):
        """Mark an op finished and release the ops waiting for it."""
        pass

    # --- Network ------------------------------------------------------------------

    def _make_subflows(self, src, dst, flow_id):
        """Return a list of Subflows for a flow, one per path from routing.route."""
        pass

    def _start_flow(self, send_op):
        """Create a flow for a send and add it to the network."""
        pass

    def _advance(self):
        """Bring every active flow up to self.now at its current rates.

        Each subflow's bits are added to results.link_bits for its own links (and to
        the flow's thz_bits if it's a THz subflow); the flow's remaining_bits goes down
        by the total over all its subflows.
        """
        pass

    def _reallocate(self):
        """Recalculate all subflow rates and schedule the next flow completion.

        Each subflow is a separate entry for max_min_rates, keyed (flow_id, index).
        A flow finishes after remaining_bits / (sum of its subflow rates).
        """
        pass


def max_min_rates(flow_links, capacities):
    """Share link capacity between flows with max-min fairness.

    flow_links: {key: [link, ...]}  (the simulator passes one key per subflow)
    capacities: {link: bits per second}
    Returns {key: rate in bits per second}.

    Max-min fair: no flow can get more without taking bandwidth from a flow that
    already has the same or less. Each flow ends up limited by its most crowded link.

    Hand-checkable examples:
        A and B both use L1 (100 bps)                       -> A = 50, B = 50
        as above, but A also uses L2 (30 bps) on its own    -> A = 30, B = 70
    """
    pass
