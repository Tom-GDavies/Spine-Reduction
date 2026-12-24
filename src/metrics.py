"""Metrics: job time, flow completion times, link utilisation.

Works on the Results of one simulator run. The headline number is the job time; the
others explain it (where the congestion was, how much traffic THz took off the spines).
"""


def summarise(results, ideal_job_time):
    """Return a dict of the main numbers for one run.

    ideal_job_time is the lower bound from traces.compute_send_times.
    """
    # TODO: a dict with at least:
    #   job_time_s:        results.job_time
    #   slowdown:          job_time / ideal_job_time (1.0 = as fast as an ideal network)
    #   num_flows
    #   fct_mean_s, fct_p99_s:      flow completion times (see flow_completion_times)
    #   thz_bytes_fraction:         share of bytes that went over THz links
    #   spine_utilisation_mean/max: see link_utilisation, wired links only
    #   num_reconfigurations, links_changed: from results.reconfigurations
    pass


def flow_completion_times(results):
    """Return the list of flow completion times (end - start) in seconds."""
    # TODO: one value per FlowRecord. For percentiles, numpy.percentile(values, 99).
    pass


def link_utilisation(results, graph):
    """Return {link resource: average utilisation over the run, from 0 to 1}."""
    # TODO: bits carried / (capacity in bits per second * job_time).
    #       routing.link_capacity_bps gives the capacity. Links that carried nothing
    #       aren't in results.link_bits: they are at 0.
    pass


def thz_bytes_fraction(results):
    """Return the share of all transferred bytes that went over THz links (0 to 1)."""
    # TODO: from FlowRecord.via_thz and size_bytes.
    #       This counts a flow by its path when it finished; if flows moved between
    #       THz and spine during a reconfiguration, results.link_bits is more exact.
    pass
