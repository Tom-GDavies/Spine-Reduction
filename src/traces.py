"""Load ATLAHS GOAL traces: the workload the simulator runs.

A GOAL file describes one training job as a dependency graph per rank (node):

    num_ranks 16
    rank 0 {
    l1: calc 23474531 cpu 1                               # compute for a fixed time (ns)
    l9: recv 1048576b from 6 tag 0000483209 cpu 2 nic 0   # wait for data from rank 6
    l87: send 1048576b to 6 tag 0010483209 cpu 3 nic 0    # send data to rank 6
    l9 requires l5                                        # l9 can't start until l5 is done
    }

Operation labels (l1, l9, ...) are only unique within their rank. Every send has a
matching recv on the other rank, with the same tag.

A GOAL trace has no timestamps: an operation starts when everything it requires has
finished. The simulator (simulator.py) runs this graph over the network, so congestion
delays later operations, and the job time it reports shows how the network affects the
job. This module only reads the trace and prepares the dependency structures:

    trace = load_trace(config)                  # (num_ranks, ops, deps)
    graph_info = build_dependency_graph(ops, deps)

compute_send_times runs the same graph on an ideal network (every transfer is
instant). Its job time is the lower bound the simulator's results are compared against.
"""

from collections import defaultdict, deque


def load_trace(config):
    """Read the trace named in config["trace"] and return num_ranks, ops, deps."""

    return parse_goal(config["trace"]["file"])


def parse_goal(path):
    """Read a GOAL file and return (num_ranks, ops, deps).

    ops:  {(rank, label): op}, where op is a dict (or tuple) holding the kind
          ("calc", "send" or "recv") and its values: duration for calc; size, peer
          rank and tag for send/recv
    deps: {(rank, label): [(rank, label), ...]}, the operations each one requires
    """

    num_ranks = None
    ops = {}
    deps = defaultdict(list)
    rank = None

    with open(path) as f:
        for line in f:
            parts = line.split()

            if not parts:
                continue

            if parts[0] == "num_ranks":
                num_ranks = int(parts[1])
            elif parts[0] == "rank":
                rank = int(parts[1])
            elif parts[0] == "}":
                pass
            elif parts[1] == "requires":
                deps[(rank, parts[0])].append((rank, parts[2]))
            else:
                label = parts[0][:-1]
                kind = parts[1]

                if kind == "calc":
                    ops[(rank, label)] = (kind, int(parts[2]))
                elif kind in ("send", "recv"):
                    ops[(rank, label)] = (kind, int(parts[2][:-1]), int(parts[4]), parts[6])
                else:
                    raise ValueError(f"GOAL file contains invalid operation {kind!r} in line: {line.strip()!r}")
            
    return num_ranks, ops, deps


def build_dependency_graph(ops, deps):
    """Return (waiting, remaining): what the simulator needs to run the graph.

    waiting:       {op: [ops that require it]}, including each send -> its recv
    remaining:     {op: number of requirements not finished yet}, counting a recv's
                   matching send as one of its requirements
    """

    send_by_key = {}
    for op, info in ops.items():
        if info[0] == "send":
            send_by_key[(op[0], info[2], info[3])] = op

    matching_send = {}
    for op, info in ops.items():
        if info[0] == "recv":
            matching_send[op] = send_by_key[(info[2], op[0], info[3])]

    waiting = defaultdict(list)
    for op, reqs in deps.items():
        for req in reqs:
            waiting[req].append(op)

    for recv, send in matching_send.items():
        waiting[send].append(recv)

    remaining = {}
    for op, info in ops.items():
        count = len(deps.get(op, ()))
        if info[0] == "recv":
            count += 1
        remaining[op] = count

    return waiting, remaining


def compute_send_times(ops, deps, time_unit_s):
    """Give every operation a start time, assuming an ideal network.

    Returns (send_times, job_time): {(rank, label): start time in seconds} for the send
    operations, and the time the last operation finishes, in seconds. This job time is
    the lower bound for the simulator: the job can't finish faster on a real network.

    Rules:
        - an operation starts when everything it requires has finished
        - calc finishes `duration` after it starts
        - send finishes the moment it starts (ideal network)
        - recv finishes when its matching send starts (or when its own
          requirements are done, whichever is later)
    """

    waiting, remaining = build_dependency_graph(ops, deps)

    ready = deque(op for op, n in remaining.items() if n == 0)
    start = {}
    job_time = 0

    while ready:
        op = ready.popleft()
        start_time = start.get(op, 0)

        if ops[op][0] == "calc":
            finish_time = start_time + ops[op][1]
        else:
            finish_time = start_time

        job_time = max(job_time, finish_time)

        for nxt in waiting.get(op, ()):
            start[nxt] = max(start.get(nxt, 0), finish_time)
            remaining[nxt] -= 1

            if remaining[nxt] == 0:
                ready.append(nxt)

    send_times = {op: start.get(op, 0) * time_unit_s for op, info in ops.items() if info[0] == "send"}
    return send_times, job_time * time_unit_s


def map_ranks_to_racks(num_ranks, racks):
    """Return {rank: rack}, assigning the trace's ranks to the racks in the graph.

    With as many ranks as racks (MoE: 16 ranks, 16 racks) rank i goes on rack i.
    With more ranks than racks, several ranks share a rack.
    Ranks are split into consecutive blocks; when they don't divide evenly, some racks get one more rank than others.
    """

    mapping = {}

    for rank in range(num_ranks):
        mapping[rank] = racks[rank * len(racks) // num_ranks]

    return mapping