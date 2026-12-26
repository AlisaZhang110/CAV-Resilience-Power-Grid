"""
sim_worker.py -- runs simulated days whose grid is already solved. Standard library + networkx only, so it also runs under
PyPy, which gives identical numbers about 2-3x faster:

    CAV_SIM_PYTHON=/path/to/pypy3 python -m coupled.experiments ...

experiments.run_days() starts it; it reads pickled jobs from stdin and writes pickled results to stdout.
"""
import pickle
import sys


def simulate(job, profiles):
    from . import config as C
    from .grid_link import GridLink
    from .sim import CoupledSim
    saved = {k: getattr(C, k) for k in job.get("config", {})}
    for k, v in job.get("config", {}).items():       # sensitivity runs: {name in config.py: value}
        setattr(C, k, v)
    try:
        sim = CoupledSim(job["seed"], job["fleets"], job["access"], set(job["built"]), job["events"],
                         GridLink(job["segments"]), signals=job.get("signals", True), profiles=profiles,
                         days=job.get("days", 1)).run()
    finally:
        for k, v in saved.items():
            setattr(C, k, v)
    out = sim.metrics()
    if job.get("by_hour"):
        out["_by_hour"] = sim.by_hour()
    if job.get("hourly"):
        out["_hourly"] = sim.hourly_series()
    if job.get("trips"):
        out["_trips"] = sim.human_trip_delay
    if job.get("probe"):
        out["_stalls"] = sim.stall_log
    return out


def main():
    from . import config  # noqa: F401  (sets the import paths)
    from av_traffic_sim_tod import load_profiles
    prof = load_profiles()
    inp, out = sys.stdin.buffer, sys.stdout.buffer
    while True:
        try:
            i, job = pickle.load(inp)
        except EOFError:
            break
        pickle.dump((i, simulate(job, prof)), out, protocol=4)
        out.flush()


if __name__ == "__main__":
    main()
