"""Run one live experiment from a TOML config.

  python scripts/run_experiment.py configs/demo3.toml
  python scripts/run_experiment.py configs/demo3.toml --policy fixed --param num_batches=4 --param threads_per_batch=1

Writes results/<timestamp>_<config>_<policy>/{config.json, telemetry.jsonl, summary.json} and prints the metrics
table (the table is the only place reference energies are used, via qcs.eval).
"""
import argparse
import json
import time
import tomllib
from pathlib import Path

from qcs import RESULTS
from qcs.eval.metrics import evaluate, print_table
from qcs.policies import get_policy
from qcs.quantum import QPUConfig
from qcs.runtime import JobSpec, Runtime, RuntimeConfig


def parse_value(v: str):
    try:
        return json.loads(v)
    except json.JSONDecodeError:
        return v


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("config")
    ap.add_argument("--policy", help="override [policy].name")
    ap.add_argument("--param", action="append", default=[], help="policy parameter override, key=value (JSON)")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    cfg = tomllib.loads(Path(args.config).read_text())
    pol = dict(cfg.get("policy", {}))
    name = args.policy or pol.pop("name", "fixed")
    pol.pop("name", None)
    if args.policy and args.policy != cfg.get("policy", {}).get("name"):
        pol = dict(cfg.get("policy_params", {}).get(args.policy, {}))
    for kv in args.param:
        k, _, v = kv.partition("=")
        pol[k] = parse_value(v)
    policy = get_policy(name, **pol)

    rt = cfg.get("runtime", {})
    rcfg = RuntimeConfig(qpu=QPUConfig(**cfg.get("qpu", {})), **rt)
    problem = cfg["problem"]
    jobs = [JobSpec(problem=j.get("problem", problem), **{k: v for k, v in j.items() if k != "problem"})
            for j in cfg["jobs"]]

    out = RESULTS / f"{time.strftime('%Y%m%d-%H%M%S')}_{Path(args.config).stem}_{name}"
    out.mkdir(parents=True, exist_ok=True)
    (out / "config.json").write_text(json.dumps(dict(config=cfg, policy=name, policy_params=pol), indent=1))
    Runtime(rcfg, jobs, policy, out, verbose=not args.quiet).run()
    print_table(evaluate(out))
    print(f"\nresults in {out}")
