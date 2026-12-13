"""Run one REPLAY (virtual time, modeled solves) from the same TOML configs as the live runtime.

  python scripts/replay.py configs/main3.toml --policy goodput
  python scripts/replay.py configs/main3.toml --policy fixed --seed 3 --param num_batches=4
  python scripts/replay.py configs/main3.toml --policy goodput --energy recorded --telemetry results/<live run>
  python scripts/replay.py configs/main3.toml --policy goodput --alone      # also run each job alone (slowdown)

Policy parameters: [policy] of the config when --policy matches its name, else [policy_params.<name>], then --param.
Writes results/<timestamp>_<config>_<policy>_replay_s<seed>/ with config.json, telemetry.jsonl, summary.json
(+ alone.json with --alone) and prints the metrics table. Classical times in a replay are MODELED.
Synthetic energy curves (the default until 16-orbital telemetry exists) test mechanics only: no conclusions.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from qcs import RESULTS  # noqa: E402
from qcs.eval.curves import slowdown  # noqa: E402
from qcs.eval.metrics import evaluate, print_table  # noqa: E402
from qcs.policies import get_policy  # noqa: E402
from qcs.sim.replay import Replay, load_config, run_alone  # noqa: E402


def policy_params(raw: dict, name: str, extra: list[str]) -> dict:
    pol = dict(raw.get("policy", {}))
    params = {k: v for k, v in pol.items() if k != "name"} if pol.get("name", "fixed") == name else \
        dict(raw.get("policy_params", {}).get(name, {}))
    for kv in extra:
        k, _, v = kv.partition("=")
        try:
            params[k] = json.loads(v)
        except json.JSONDecodeError:
            params[k] = v
    return params


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("config")
    ap.add_argument("--policy")
    ap.add_argument("--param", action="append", default=[])
    ap.add_argument("--seed", type=int)
    ap.add_argument("--energy", choices=["synthetic", "recorded"])
    ap.add_argument("--telemetry", nargs="+", help="live run dirs or telemetry.jsonl files (recorded energy)")
    ap.add_argument("--alone", action="store_true", help="also replay each job alone, for slowdown")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()

    over = {k: v for k, v in (("seed", args.seed), ("energy", args.energy), ("telemetry", args.telemetry))
            if v is not None}
    cfg, jobs, raw = load_config(args.config, **over)
    name = args.policy or raw.get("policy", {}).get("name", "fixed")
    params = policy_params(raw, name, args.param)
    out = args.out or RESULTS / f"{time.strftime('%Y%m%d-%H%M%S')}_{Path(args.config).stem}_{name}_replay_s{cfg.seed}"
    out.mkdir(parents=True, exist_ok=True)
    (out / "config.json").write_text(json.dumps(dict(config=raw, policy=name, policy_params=params,
                                                     replay=dataclasses.asdict(cfg)), indent=1, default=str))
    Replay(cfg, jobs, get_policy(name, **params), out).run()
    ev = evaluate(out)
    print_table(ev)
    if args.alone:
        alone = run_alone(cfg, jobs, lambda: get_policy(name, **params))
        sd = slowdown(json.loads((out / "summary.json").read_text()), alone)
        (out / "alone.json").write_text(json.dumps(dict(alone_jct_s=alone, slowdown=sd), indent=1))
        print("slowdown (JCT shared / JCT alone): " + ", ".join(f"{k}={v:.2f}" for k, v in sd.items() if v))
    print(f"\nresults in {out}")


if __name__ == "__main__":
    main()
