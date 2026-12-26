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

        return sum(subflow.rate_bps for subflow in self.subflows)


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
        self.graph = graph
        self.rank_to_rack = rank_to_rack
        self.overlay = overlay

        _, ops, deps = trace
        self.ops = ops
        self.deps = deps

        self.time_unit_s = config["trace"]["time_unit_s"]
        self.latency_s = config["simulation"]["latency_s"]
        self.reconfig_interval_s = config["simulation"]["reconfig_interval_s"]

        self.waiting, self.remaining = build_dependency_graph(ops, deps)

        self.now = 0.0
        self.events = []
        self.seq = 0
        self.ready = deque()
        self.active = {}
        self.next_flow_id = 0
        self.flows_version = 0
        self.last_update = 0.0
        self.finished_ops = 0
        self.results = Results()


    def run(self):
        """Run the whole trace and return a Results."""

        for op, count in self.remaining.items():
            if count == 0:
                self.ready.append(op)

        self._process_ready()

        if self.overlay is not None:
            self._schedule(self.now + self.reconfig_interval_s, "reconfigure")

        while self.events:
            time, _, kind, payload = heapq.heappop(self.events)

            self.now = time

            if kind == "calc_done":
                self._on_calc_done(payload)
            elif kind == "flows_check":
                self._on_flows_check(payload)
            elif kind == "delivered":
                self._on_delivered(payload)
            elif kind == "reconfigure":
                self._on_reconfigure(payload)

            self._process_ready()

            if self.finished_ops == len(self.ops):
                break

        if self.finished_ops != len(self.ops):
            raise RuntimeError(f"{self.finished_ops}/{len(self.ops)} were not finished")

        self.results.job_time = self.now
        return self.results

    # --- Events -------------------------------------------------------------------

    def _schedule(self, time, kind, payload=None):
        """Put an event on the queue."""

        heapq.heappush(self.events, (time, self.seq, kind, payload))
        self.seq += 1


    def _on_calc_done(self, op):
        """A calc has finished."""
        self._finish_op(op)


    def _on_delivered(self, send_op):
        """A send's data has arrived: the send is finished, which frees its recv."""
        self._finish_op(send_op)


    def _on_flows_check(self, version):
        """The earliest flow should have finished, unless rates changed since.

        Finished flows are removed, recorded as FlowRecords, and their send is
        delivered latency_s later.
        """
        if version != self.flows_version:
            return

        self._advance()

        finished = [flow for flow in self.active.values() if flow.remaining_bits < 1.0]

        for flow in finished:
            self.active.pop(flow.flow_id)

            finished_record = FlowRecord(
                flow_id=flow.flow_id,
                src=flow.src,
                dst=flow.dst,
                size_bytes=flow.size_bytes,
                start_time=flow.start_time,
                end_time=self.now,
                thz_bits=flow.thz_bits
            )

            self.results.flows.append(finished_record)
            self._schedule(self.now + self.latency_s, "delivered", flow.send_op)

        self._reallocate()


    def _on_reconfigure(self, _payload):
        """Reselect the THz links for the current traffic.

        Afterwards every active flow is routed again, so a flow can gain a THz subflow
        (a new link to its destination) or lose one (its link was removed).
        """
        self._advance()

        demand = {}
        for flow in self.active.values():
            key = (flow.src, flow.dst)
            demand[key] = demand.get(key, 0.0) + flow.remaining_bits

        added, removed = self.overlay.reconfigure(self.graph, demand)
        self.results.reconfigurations.append((self.now, len(added), len(removed)))

        for flow in self.active.values():
            flow.subflows = self._make_subflows(flow.src, flow.dst, flow.flow_id)

        self._reallocate()

        if self.events:
            self._schedule(self.now + self.reconfig_interval_s, "reconfigure")

    # --- Operations ---------------------------------------------------------------

    def _process_ready(self):
        """Start every op in self.ready."""

        while self.ready:
            op = self.ready.popleft()

            info = self.ops[op]
            kind = info[0]

            if kind == "calc":
                duration_s = info[1] * self.time_unit_s
                self._schedule(self.now + duration_s, "calc_done", op)
            elif kind == "recv":
                self._finish_op(op)
            elif kind == "send":
                sender = op[0]
                receiver = info[2]

                src = self.rank_to_rack[sender]
                dst = self.rank_to_rack[receiver]

                if src == dst:
                    self._finish_op(op)
                else:
                    self._start_flow(op)
        

    def _finish_op(self, op):
        """Mark an op finished and release the ops waiting for it."""
        
        self.finished_ops += 1

        for next_op in self.waiting.get(op, ()):
            self.remaining[next_op] -= 1

            if self.remaining[next_op] == 0:
                self.ready.append(next_op)


    # --- Network ------------------------------------------------------------------

    def _make_subflows(self, src, dst, flow_id):
        """Return a list of Subflows for a flow, one per path from routing.route."""

        subflows = []

        for path in route(self.graph, src, dst, flow_id):
            links = path_links(self.graph, path)
            via_thz = any(link[0] == "thz" for link in links)

            subflows.append(Subflow(path, links, via_thz))

        return subflows


    def _start_flow(self, send_op):
        """Create a flow for a send and add it to the network."""

        info = self.ops[send_op]
        size_bytes = info[1]
        recv_rank = info[2]
        send_rank = send_op[0]

        dst = self.rank_to_rack[recv_rank]
        src = self.rank_to_rack[send_rank]

        flow_id = self.next_flow_id
        self.next_flow_id += 1

        subflows = self._make_subflows(src, dst, flow_id)

        self._advance()

        flow = Flow(
            flow_id=flow_id,
            send_op=send_op,
            src=src,
            dst=dst,
            size_bytes=size_bytes,
            start_time=self.now,
            subflows=subflows,
            remaining_bits=size_bytes*8
        )

        self.active[flow_id] = flow

        self._reallocate()


    def _advance(self):
        """Bring every active flow up to self.now at its current rates.

        Each subflow's bits are added to results.link_bits for its own links (and to
        the flow's thz_bits if it's a THz subflow); the flow's remaining_bits goes down
        by the total over all its subflows.
        """

        dt = self.now - self.last_update

        for flow in self.active.values():
            for subflow in flow.subflows:
                bits = subflow.rate_bps * dt

                flow.remaining_bits -= bits

                if subflow.via_thz:
                    flow.thz_bits += bits

                for link in subflow.links:
                    self.results.link_bits[link] = self.results.link_bits.get(link, 0.0) + bits

        self.last_update = self.now


    def _reallocate(self):
        """Recalculate all subflow rates and schedule the next flow completion.

        Each subflow is a separate entry for max_min_rates, keyed (flow_id, index).
        A flow finishes after remaining_bits / (sum of its subflow rates).
        """

        flow_links = {}
        for flow_id, flow in self.active.items():
            for i, subflow in enumerate(flow.subflows):
                flow_links[(flow_id, i)] = subflow.links

        capacities = {}
        for links in flow_links.values():
            for link in links:
                capacities[link] = link_capacity_bps(self.graph, link)

        rates = max_min_rates(flow_links, capacities)
        for (flow_id, i), rate in rates.items():
            self.active[flow_id].subflows[i].rate_bps = rate

        self.flows_version += 1

        earliest = None
        for flow in self.active.values():
            rate = flow.rate_bps
            if rate <= 0:
                continue
            end_time = self.now + flow.remaining_bits / rate
            if earliest is None or end_time < earliest:
                earliest = end_time

        if earliest is not None:
            self._schedule(earliest, "flows_check", self.flows_version)


def max_min_rates(flow_links, capacities):
    """Share link capacity between flows with max-min fairness.

    flow_links: {key: [link, ...]}  (the simulator passes one key per subflow)
    capacities: {link: bits per second}
    Returns {key: rate in bits per second}.

    Max-min fair: no flow can get more without taking bandwidth from a flow that
    already has the same or less. Each flow ends up limited by its most crowded link.
    """

    rates = {}
    spare = dict(capacities)
    unfixed = set(flow_links)

    while unfixed:

        count = {}
        for flow in unfixed:
            for link in flow_links[flow]:
                count[link] = count.get(link, 0) + 1

        bottleneck = None
        smallest_share = None
        for link in count:
            share = spare[link] / count[link]
            if smallest_share is None or share < smallest_share:
                smallest_share = share
                bottleneck = link

        to_fix = [flow for flow in unfixed if bottleneck in flow_links[flow]]

        for flow in to_fix:
            rates[flow] = smallest_share

            for link in flow_links[flow]:
                spare[link] -= smallest_share

            unfixed.remove(flow)

    return rates