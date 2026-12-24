"""Metrics: job time, flow completion times, link utilisation.

Works on the Results of one simulator run. The headline number is the job time; the
others explain it (where the congestion was, how much traffic THz took off the spines).
"""


def summarise(results, ideal_job_time):
    """Return a dict of the main numbers for one run.

    ideal_job_time is the lower bound from traces.compute_send_times.

    Keys: job_time_s, slowdown (job_time / ideal_job_time; 1.0 = as fast as an ideal
    network), num_flows, fct_mean_s, fct_p99_s, thz_bytes_fraction,
    spine_utilisation_mean, spine_utilisation_max (wired links only),
    num_reconfigurations, links_changed.
    """
    pass


def flow_completion_times(results):
    """Return the list of flow completion times (end - start) in seconds."""
    pass


def link_utilisation(results, graph):
    """Return {link resource: average utilisation over the run, from 0 to 1}.

    Utilisation = bits carried / (capacity in bits/s * job_time). Links that carried
    nothing aren't in results.link_bits: they are at 0.
    """
    pass


def thz_bytes_fraction(results):
    """Return the share of all transferred bits that went over THz links (0 to 1).

    Uses FlowRecord.thz_bits against each flow's total size. A flow can be split across
    THz and wired subflows, so this is a fraction of bits, not of flows.
    """
    pass
