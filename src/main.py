"""Run one experiment from a config file.

Usage:
    python src/main.py configs/baseline.yaml
"""

import argparse
from pathlib import Path

import yaml

from topology import build_topology
from thz import ThzOverlay


def load_config(path):
    """Read a YAML config file into a dict."""
    with open(path) as f:
        return yaml.safe_load(f)


def run_experiment(config):
    """Run one simulation using the settings in config."""
    # 1. Build the leaf-spine topology (topology.py)
    network = build_topology(config)

    # 2. Add the THz overlay if enabled (thz.py)
    overlay = None
    if config["thz"]["enabled"]:
        overlay = ThzOverlay(network, config)
        overlay.reconfigure(network)

    # 3. Load the GOAL trace and put its ranks on racks (traces.py)
    # TODO: trace = load_trace(config); rank_to_rack = map_ranks_to_racks(...);
    #       ideal job time from compute_send_times, for comparison

    # 4. Run the simulation (simulator.py, routing.py)
    # TODO: results = Simulator(network, trace, rank_to_rack, config, overlay).run()

    # 5. Compute metrics (metrics.py)
    # TODO: summary = summarise(results, ideal_job_time)

    # 6. Save results to config["output_dir"]
    # TODO
    pass


def main():
    parser = argparse.ArgumentParser(description="Run a data center simulation experiment.")
    parser.add_argument("config", type=Path, help="Path to a YAML config file")
    args = parser.parse_args()

    config = load_config(args.config)
    print(f"Loaded config: {args.config}")

    run_experiment(config)


if __name__ == "__main__":
    main()
