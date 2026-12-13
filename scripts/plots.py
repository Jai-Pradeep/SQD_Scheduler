"""Figures from run directories (live or replay). Static PNGs for docs/results/.

  python scripts/plots.py pareto   results/run1 results/run2 ... --out docs/results/pareto.png
  python scripts/plots.py equal    results/run1 results/run2 ... --out docs/results/cost_equal_error.png [--target 1.6]
  python scripts/plots.py timeline results/run1 --out docs/results/timeline.png

pareto    final mean error vs total core-seconds and vs total QPU-seconds, one point per run, a front per policy
equal     per job, each run's core-seconds to reach the same error (the worst final error of the runs, or --target)
timeline  per job lane, one bar per iteration (K x p cores, labeled), and total allocated cores over time

Every figure states in its title whether classical times are measured (live) or modeled (replay), and whether
errors are against FCI or a synthetic limit. Colors follow the policy, never its rank; markers repeat the
identity for readers who cannot rely on color.
"""
from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from qcs.eval.curves import equal_error_table, pareto_front, read_run, run_point, timeline  # noqa: E402

# Fixed color per policy (reference palette slots 1-3 + neutral gray for the baseline); markers as second channel.
STYLE = {
    "goodput": ("#257de0", "o"),
    "fixed": ("#7a7a7a", "s"),
    "cpu_adaptive": ("#f47230", "^"),
    "pollux": ("#00b894", "D"),
}
OTHER = ("#b0b0b0", "x")
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"


def style(policy: str):
    return STYLE.get(policy, OTHER)


def _axes(ax, xlabel, ylabel):
    ax.set_xlabel(xlabel, color=INK2)
    ax.set_ylabel(ylabel, color=INK2)
    ax.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=INK2)


def _provenance(points) -> str:
    modes = {p["mode"] for p in points}
    kinds = {k for p in points for k in p["ref_kinds"]}
    a = "classical time MODELED (replay)" if modes == {"replay"} else (
        "classical time MEASURED (live)" if modes == {"live"} else "MIXED live/replay")
    b = "error vs SYNTHETIC limit (mechanics only)" if "synthetic" in kinds else "error vs FCI"
    return f"{a}; QPU time modeled; {b}"


def pareto(run_dirs, out: Path) -> None:
    pts = [run_point(r) for r in run_dirs]
    pts = [p for p in pts if p["mean_error_mha"] is not None]
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2), constrained_layout=True)
    for ax, key, label in ((axes[0], "core_s", "total core-seconds (allocated)"),
                           (axes[1], "qpu_s", "total QPU-seconds (modeled)")):
        by_pol = defaultdict(list)
        for p in pts:
            by_pol[p["policy"]].append(p)
        for pol, ps in sorted(by_pol.items()):
            c, m = style(pol)
            xy = [(p[key], p["mean_error_mha"]) for p in ps]
            ax.scatter(*zip(*xy), s=64, color=c, marker=m, edgecolor="white", linewidth=2, label=pol, zorder=3)
            front = [xy[i] for i in pareto_front(xy)]
            if len(front) > 1:
                ax.plot(*zip(*front), color=c, linewidth=2, zorder=2)
        ax.axhline(1.6, color=INK2, linewidth=1, linestyle=(0, (4, 3)))
        ax.annotate("chemical accuracy 1.6 mHa", (1, 1.6), xycoords=("axes fraction", "data"), ha="right",
                    va="bottom", color=INK2, fontsize=8)
        _axes(ax, label, "mean final error (mHa)")
    axes[0].legend(frameon=False, labelcolor=INK)
    fig.suptitle(f"Error vs cost, one point per run\n{_provenance(pts)}", color=INK, fontsize=10)
    fig.savefig(out, dpi=150)
    plt.close(fig)


def equal(run_dirs, out: Path, target: float | None) -> None:
    tab = equal_error_table(run_dirs, target)
    pts = [run_point(r) for r in run_dirs]
    runs = list(tab["cost"])
    pol_of = {p["run"]: p["policy"] for p in pts}
    jobs = sorted(tab["targets"])
    fig, ax = plt.subplots(figsize=(max(6, 1.6 * len(jobs) * len(runs) / 2), 4.2), constrained_layout=True)
    width = 0.8 / max(1, len(runs))
    n_per_pol = defaultdict(int)
    for run in runs:
        n_per_pol[pol_of.get(run, run)] += 1
    for i, run in enumerate(runs):
        pol = pol_of.get(run, run)
        c, _ = style(pol)
        xs = np.arange(len(jobs)) + (i - (len(runs) - 1) / 2) * width
        vals = [tab["cost"][run][j] for j in jobs]
        label = pol if n_per_pol[pol] == 1 else f"{pol} ({Path(run).name})"
        ax.bar(xs, [v or 0 for v in vals], width=width - 0.02, color=c, label=label)
        for x, v in zip(xs, vals):
            ax.annotate("not reached" if v is None else f"{v:.0f}", (x, v or 0), ha="center", va="bottom",
                        fontsize=7, color=INK2, rotation=90 if v is None else 0)
    ax.set_xticks(np.arange(len(jobs)),
                  [f"{j}\n(target {tab['targets'][j]:.2f} mHa)" if tab["targets"][j] is not None else j for j in jobs])
    _axes(ax, "", "core-seconds to reach the target")
    ax.legend(frameon=False, fontsize=8)
    fig.suptitle(f"Cost at equal error\n{_provenance(pts)}", color=INK, fontsize=10)
    fig.savefig(out, dpi=150)
    plt.close(fig)


def timeline_plot(run_dir, out: Path) -> None:
    bars = timeline(run_dir)
    summary, _ = read_run(run_dir)
    jobs = [j["job_id"] for j in summary["jobs"]]
    lane = {j: i for i, j in enumerate(jobs)}
    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(10, 1.2 + 0.6 * len(jobs) + 2.2), sharex=True,
                                  gridspec_kw=dict(height_ratios=[max(1, len(jobs)), 2]), constrained_layout=True)
    for b in bars:
        ax.barh(lane[b["job_id"]], b["t_end"] - b["t_start"], left=b["t_start"], height=0.6, color="#257de0",
                edgecolor="white", linewidth=2)
        if b["t_end"] - b["t_start"] > 0.03 * max(x["t_end"] for x in bars):
            ax.text((b["t_start"] + b["t_end"]) / 2, lane[b["job_id"]], f"{b['k']}x{b['p']}", ha="center",
                    va="center", color="white", fontsize=7)
    ax.set_yticks(range(len(jobs)), jobs)
    ax.invert_yaxis()
    _axes(ax, "", "")
    ev = sorted({b["t_start"] for b in bars} | {b["t_end"] for b in bars})
    used = [sum(b["cores"] for b in bars if b["t_start"] <= t < b["t_end"]) for t in ev]
    ax2.step(ev, used, where="post", color="#257de0", linewidth=2)
    ax2.axhline(summary["total_cores"], color=INK2, linewidth=1, linestyle=(0, (4, 3)))
    ax2.annotate(f"total cores {summary['total_cores']}", (1, summary["total_cores"]),
                 xycoords=("axes fraction", "data"), ha="right", va="bottom", color=INK2, fontsize=8)
    _axes(ax2, "time (s)", "cores allocated")
    kind = "MODELED (replay)" if summary.get("mode") == "replay" else "MEASURED (live)"
    fig.suptitle(f"Core allocation, policy {summary['policy']} (bar label = K batches x p threads)\n"
                 f"time axis: classical {kind}, QPU modeled", color=INK, fontsize=10)
    fig.savefig(out, dpi=150)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["pareto", "equal", "timeline"])
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--target", type=float, help="fixed error target in mHa (equal); default: worst final error")
    args = ap.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    if args.kind == "pareto":
        pareto(args.runs, args.out)
    elif args.kind == "equal":
        equal(args.runs, args.out, args.target)
    else:
        timeline_plot(args.runs[0], args.out)
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
