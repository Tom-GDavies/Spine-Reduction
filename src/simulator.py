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

Bandwidth sharing (flow-level model)
------------------------------------
Each active flow has a rate in bits/s. Rates are recalculated with max-min fairness
whenever a flow starts or finishes, or the THz links change. Between those moments rates
are constant, so a flow's remaining bits fall in a straight line, and the time the next
flow finishes can be calculated. Only that one completion is kept on the queue; when the
rates change it is out of date, so each "flows_check" event carries a version number and
stale ones are ignored.
"""

import heapq
from collections import deque
from dataclasses import dataclass, field

from routing import link_capacity_bps, path_links, route
from traces import build_dependency_graph


@dataclass
class Flow:
    """A transfer in progress, created when a send starts."""

    flow_id: int
    send_op: tuple          # (rank, label) of the send that started it
    src: str                # source rack
    dst: str                # destination rack
    size_bytes: int
    start_time: float       # seconds
    path: list              # nodes, from routing.route
    links: list             # link resources, from routing.path_links
    remaining_bits: float
    rate_bps: float = 0.0


@dataclass
class FlowRecord:
    """What the metrics need about a finished flow."""

    flow_id: int
    src: str
    dst: str
    size_bytes: int
    start_time: float
    end_time: float
    via_thz: bool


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
        """
        # TODO: store graph, ops, rank_to_rack, overlay, time_unit_s (config["trace"]),
        #       latency_s and reconfig_interval_s (config["simulation"]).
        #       Get waiting, remaining from build_dependency_graph.
        #       State that changes during the run:
        #           self.now = 0.0
        #           self.events = []             heap of (time, seq, kind, payload)
        #           self.seq = 0                  tie-breaker so equal times never
        #                                         compare payloads
        #           self.ready = deque()          ops whose requirements are all done
        #           self.active = {}              {flow_id: Flow}
        #           self.next_flow_id = 0
        #           self.flows_version = 0        see "flows_check" in the module docs
        #           self.last_update = 0.0        when remaining_bits were last updated
        #           self.finished_ops = 0
        #           self.results = Results()
        pass

    def run(self):
        """Run the whole trace and return a Results."""
        # TODO:
        #   1. put every op with remaining == 0 in self.ready, and call
        #      self._process_ready() to start them
        #   2. if there is an overlay, schedule the first "reconfigure"
        #   3. loop while self.events is not empty:
        #        pop the earliest event (heapq.heappop), set self.now to its time,
        #        and call the handler for its kind (_on_calc_done, _on_flows_check,
        #        _on_delivered, _on_reconfigure); then self._process_ready()
        #   4. check every op finished (self.finished_ops == len(ops)), set
        #      results.job_time, and return self.results
        pass

    # --- Events -------------------------------------------------------------------

    def _schedule(self, time, kind, payload=None):
        """Put an event on the queue."""
        # TODO: heapq.heappush(self.events, (time, self.seq, kind, payload)), then
        #       add 1 to self.seq
        pass

    def _on_calc_done(self, op):
        """A calc has finished."""
        # TODO: self._finish_op(op)
        pass

    def _on_delivered(self, send_op):
        """A send's data has arrived: the send is finished, which frees its recv."""
        # TODO: self._finish_op(send_op)
        pass

    def _on_flows_check(self, version):
        """The earliest flow should have finished, unless rates changed since."""
        # TODO: ignore it if version != self.flows_version (rates changed since it was
        #       scheduled). Otherwise: self._advance(), then for every active flow with
        #       remaining_bits close to 0 (allow a tiny tolerance, e.g. 1e-6, for
        #       floating-point error): remove it, record a FlowRecord, and schedule
        #       "delivered" for its send_op at now + latency_s. Then self._reallocate().
        pass

    def _on_reconfigure(self, _payload):
        """Reselect the THz links for the current traffic."""
        # TODO:
        #   1. self._advance()
        #   2. demand = {(src, dst): bytes still to send} over the active flows
        #   3. added, removed = self.overlay.reconfigure(self.graph, demand), and
        #      record (now, len(added), len(removed)) in results.reconfigurations
        #   4. give every active flow a new path (route + path_links): flows on a
        #      removed link must move, and flows that can now use a new THz link may
        #   5. self._reallocate()
        #   6. schedule the next "reconfigure" at now + reconfig_interval_s, but only
        #      if the job isn't finished yet (otherwise the loop never ends)
        pass

    # --- Operations ---------------------------------------------------------------

    def _process_ready(self):
        """Start every op in self.ready."""
        # TODO: loop while self.ready: take an op (popleft) and look at its kind:
        #   calc: schedule "calc_done" at now + duration * time_unit_s
        #   send: if both ranks are on the same rack, self._finish_op(op) straight
        #         away; otherwise self._start_flow(op)
        #   recv: its matching send already finished (it was a requirement), so
        #         self._finish_op(op)
        # Use a loop rather than recursion: finishing an op can make more ops ready,
        # which _finish_op adds to self.ready, and long chains would hit Python's
        # recursion limit.
        pass

    def _finish_op(self, op):
        """Mark an op finished and release the ops waiting for it."""
        # TODO: add 1 to finished_ops. For each op in waiting.get(op, ()): subtract 1
        #       from its remaining count, and append it to self.ready when it reaches 0.
        pass

    # --- Network ------------------------------------------------------------------

    def _start_flow(self, send_op):
        """Create a flow for a send and add it to the network."""
        # TODO: the send's size and destination rank are in ops[send_op]; racks come
        #       from rank_to_rack. Get path = route(...) and links = path_links(...),
        #       build a Flow (remaining_bits = size_bytes * 8), add it to self.active,
        #       then self._advance() and self._reallocate() (the new flow changes
        #       everyone's share).
        pass

    def _advance(self):
        """Bring every active flow up to self.now at its current rate."""
        # TODO: dt = now - last_update. For each active flow:
        #       bits = rate_bps * dt; subtract from remaining_bits; add to
        #       results.link_bits for each of its links. Then last_update = now.
        pass

    def _reallocate(self):
        """Recalculate all flow rates and schedule the next flow completion."""
        # TODO:
        #   1. rates = max_min_rates({flow_id: flow.links}, capacities), where
        #      capacities = {link: link_capacity_bps(graph, link)} for every link
        #      in use. Set each flow's rate_bps.
        #   2. add 1 to flows_version (any "flows_check" already queued is now stale)
        #   3. if there are active flows: the next to finish is the smallest
        #      remaining_bits / rate_bps; schedule "flows_check" at now + that,
        #      with the new version
        pass


def max_min_rates(flow_links, capacities):
    """Share link capacity between flows with max-min fairness.

    flow_links: {flow_id: [link, ...]}
    capacities: {link: bits per second}
    Returns {flow_id: rate in bits per second}.

    Max-min fair: no flow can get more without taking bandwidth from a flow that
    already has the same or less. Each flow ends up limited by its most crowded link.
    """
    # TODO: progressive filling ("water-filling"):
    #   - every flow starts unfixed; track each link's spare capacity
    #   - repeat until every flow is fixed:
    #       for each link with unfixed flows on it, its fair share is
    #           spare capacity / number of unfixed flows on it
    #       find the link with the smallest fair share (the bottleneck); give that
    #       share to every unfixed flow on it, mark them fixed, and subtract their
    #       rates from the spare capacity of every link they use
    # Check it by hand:
    #   flows A and B both use link L1 (100 bps)              -> A = 50, B = 50
    #   as above, but A also uses link L2 (30 bps) on its own -> A = 30, B = 70
    #   (A is limited to 30 by L2, so B gets the rest of L1)
    pass
