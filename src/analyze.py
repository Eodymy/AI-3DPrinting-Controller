#!/usr/bin/env python3
"""Builds every metric and chart from the raw run files into 05_analysis/.

  .venv/bin/python controller/analyze.py

Reads only: 03_runs/*/<ID>_run.json, _quality.json, _ai_actions.jsonl, _ai_ratings.jsonl, _telemetry.csv.
Writes: 05_analysis/metrics.json, 05_analysis/REPORT.md and PNG charts. Safe to run at any time; with
no data it says so instead of drawing empty charts.

Fixed colours (same everywhere): AI-off blue, AI-on orange, AI-watch-only aqua (reference palette
slots 1-3, validated as a set).
"""
import collections, csv, glob, json, math, os, statistics, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ANALYSIS, RUNS, read_json, stamp, write_json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats

MODES = ["AI-off", "AI-on", "AI-watch-only"]
COLOR = {"AI-off": "#2a78d6", "AI-on": "#eb6834", "AI-watch-only": "#1baf7a"}
INK, INK2, MUTED, GRID, AXIS, SURFACE = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7", "#fcfcfb"
RATING_COLOR = {"helped": "#0ca30c", "neutral": "#898781", "hurt": "#d03b3b", "cant_tell": "#c3c2b7"}
SUCCESS = {"success"}

plt.rcParams.update({"figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "axes.edgecolor": AXIS,
                     "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "text.color": INK,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.spines.top": False,
                     "axes.spines.right": False, "font.size": 10, "axes.titlesize": 12, "axes.titleweight": "bold",
                     "axes.titlelocation": "left", "legend.frameon": False})


def load_runs():
    runs = []
    for path in sorted(glob.glob(os.path.join(RUNS, "P-*", "P-*_run.json"))):
        r = read_json(path, {})
        rid = r.get("before", {}).get("print_id")
        if not rid:
            continue
        d = os.path.dirname(path)
        r["quality"] = read_json(os.path.join(d, f"{rid}_quality.json"), {})
        r["actions"] = [json.loads(l) for l in open(os.path.join(d, f"{rid}_ai_actions.jsonl"))] \
            if os.path.exists(os.path.join(d, f"{rid}_ai_actions.jsonl")) else []
        r["ratings"] = [json.loads(l) for l in open(os.path.join(d, f"{rid}_ai_ratings.jsonl"))] \
            if os.path.exists(os.path.join(d, f"{rid}_ai_ratings.jsonl")) else []
        r["telemetry_path"] = os.path.join(d, f"{rid}_telemetry.csv")
        runs.append(r)
    return runs


def telemetry(path):
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return list(csv.DictReader(f))


def temp_errors(rows):
    """Nozzle actual - target while printing, counted only after the nozzle first reaches each target
    (within 2 C), so the start routine's heat-up and probing temperatures are not counted as instability."""
    out, target, settled = [], None, False
    for r in rows:
        if r["state"] != "printing" or r["noz_t"] in ("", "0.0") or float(r["noz_t"]) <= 0:
            continue
        t, err = float(r["noz_t"]), float(r["noz"]) - float(r["noz_t"])
        if t != target:
            target, settled = t, False
        if not settled and abs(err) < 2:
            settled = True
        if settled:
            out.append(err)
    return out


def diff_ci(a, b):
    """Difference of means (a - b) with a 95% Welch confidence interval."""
    if len(a) < 2 or len(b) < 2:
        return None
    ma, mb = statistics.mean(a), statistics.mean(b)
    va, vb = statistics.variance(a) / len(a), statistics.variance(b) / len(b)
    se = math.sqrt(va + vb)
    df = (va + vb) ** 2 / ((va ** 2) / (len(a) - 1) + (vb ** 2) / (len(b) - 1)) if se else 1
    t = stats.t.ppf(0.975, df)
    return {"diff": round(ma - mb, 2), "ci95": [round(ma - mb - t * se, 2), round(ma - mb + t * se, 2)],
            "welch_p": round(stats.ttest_ind(a, b, equal_var=False).pvalue, 4)}


def metrics(runs):
    started = [r for r in runs if r.get("after", {}).get("outcome") != "not_started"]
    out = {"computed_at": stamp(), "prints": len(started), "runs_logged": len(runs), "by_mode": {}}
    for m in MODES:
        # parts of a job that never began printing are kept in the run log but are not prints started
        rs = [r for r in runs if r["before"]["mode"] == m and r.get("after", {}).get("outcome") != "not_started"]
        done = [r for r in rs if r.get("after")]
        q = [r["quality"]["quality_score"] for r in rs if r["quality"].get("quality_score") is not None]
        terr = [e for r in rs for e in temp_errors(telemetry(r["telemetry_path"]))]
        ratios = []
        for r in done:
            est = r["before"].get("slicer_settings", {}).get("estimated printing time (normal mode)")
            if est and r["after"].get("actual_time_s"):
                secs = sum(int(n) * {"d": 86400, "h": 3600, "m": 60, "s": 1}[u]
                           for n, u in __import__("re").findall(r"(\d+)([dhms])", est))
                if secs:
                    ratios.append(r["after"]["actual_time_s"] / secs)
        actions = [a for r in rs for a in r["actions"] if a["decision"] != "no_action"]
        ratings = [x for r in rs for x in r["ratings"]]
        rated = [x["rating"] for x in ratings]
        out["by_mode"][m] = {
            "n_started": len(rs), "n_finished": len(done),
            "success": sum(r["after"]["outcome"] in SUCCESS for r in done),
            "success_rate": round(sum(r["after"]["outcome"] in SUCCESS for r in done) / len(done), 3) if done else None,
            "quality_n": len(q), "quality_mean": round(statistics.mean(q), 1) if q else None,
            "quality_sd": round(statistics.stdev(q), 1) if len(q) > 1 else None,
            "quality_range": [min(q), max(q)] if q else None,
            "mae_mm_mean": round(statistics.mean(r["quality"]["mae_mm"] for r in rs if r["quality"].get("mae_mm") is not None), 4)
            if any(r["quality"].get("mae_mm") is not None for r in rs) else None,
            "temp_stability_sd_c": round(statistics.pstdev(terr), 3) if len(terr) > 1 else None,
            "print_time_ratio_mean": round(statistics.mean(ratios), 3) if ratios else None,
            "ai_checks": sum(len(r["actions"]) for r in rs), "ai_actions": len(actions),
            "action_precision": round(rated.count("helped") / len(rated), 3) if rated else None,
            "false_alarms": sum(x.get("edge_case") == "false_alarm" for x in ratings),
            "misses": sum(x.get("edge_case") == "miss" for x in ratings),
            "failure_codes": dict(collections.Counter(r["after"].get("failure_code") for r in done if r["after"].get("failure_code")))}
    on = [r["quality"]["quality_score"] for r in runs if r["before"]["mode"] == "AI-on" and r["quality"].get("quality_score") is not None]
    off = [r["quality"]["quality_score"] for r in runs if r["before"]["mode"] == "AI-off" and r["quality"].get("quality_score") is not None]
    out["quality_on_vs_off"] = diff_ci(on, off)
    if on and off:
        out["improvement_pct"] = round((statistics.mean(on) - statistics.mean(off)) / statistics.mean(off) * 100, 1)
    # paired: same G-code checksum, same spool, same day
    pairs = collections.defaultdict(dict)
    for r in runs:
        b = r["before"]
        if r["quality"].get("quality_score") is not None:
            pairs[(b["gcode_sha256"], b["spool_id"], b["planned_at"][:10])][b["mode"]] = r["quality"]["quality_score"]
    paired = [(p["AI-on"], p["AI-off"]) for p in pairs.values() if "AI-on" in p and "AI-off" in p]
    out["paired_n"] = len(paired)
    if len(paired) >= 6:
        out["paired_wilcoxon_p"] = round(stats.wilcoxon([a - b for a, b in paired]).pvalue, 4)
    s_on, s_off = out["by_mode"]["AI-on"], out["by_mode"]["AI-off"]
    if s_on["n_finished"] and s_off["n_finished"]:
        table = [[s_on["success"], s_on["n_finished"] - s_on["success"]], [s_off["success"], s_off["n_finished"] - s_off["success"]]]
        out["success_fisher_p"] = round(stats.fisher_exact(table).pvalue, 4)
    return out


def save(fig, name):
    fig.tight_layout()
    fig.savefig(os.path.join(ANALYSIS, name), dpi=150)
    plt.close(fig)
    return name


def charts(runs, m):
    made = []
    scored = [r for r in runs if r["quality"].get("quality_score") is not None]
    if scored:
        fig, ax = plt.subplots(figsize=(6, 4))
        for i, mode in enumerate(MODES):
            q = [r["quality"]["quality_score"] for r in scored if r["before"]["mode"] == mode]
            if q:
                ax.scatter([i + (j % 5 - 2) * 0.04 for j in range(len(q))], q, s=40, color=COLOR[mode],
                           edgecolor=SURFACE, linewidth=1.5, zorder=3)
                ax.hlines(statistics.median(q), i - 0.25, i + 0.25, color=INK, linewidth=2, zorder=4)
        ax.set_xticks(range(len(MODES)), [f"{mo}\nn = {sum(r['before']['mode'] == mo for r in scored)}" for mo in MODES])
        ax.set_ylabel("Quality score (0-100)")
        ax.set_ylim(0, 100)
        d = m.get("quality_on_vs_off")
        ax.set_title(f"AI-on minus AI-off: {d['diff']:+} points (95% CI {d['ci95'][0]} to {d['ci95'][1]})" if d
                     else "Quality score per print (line = median)")
        made.append(save(fig, "quality_by_mode.png"))
    done = {mo: v for mo, v in m["by_mode"].items() if v["n_finished"]}
    if done:
        fig, ax = plt.subplots(figsize=(6, 3.5))
        names = list(done)
        rates = [done[n]["success_rate"] * 100 for n in names]
        bars = ax.bar(names, rates, color=[COLOR[n] for n in names], width=0.5, edgecolor=SURFACE, linewidth=2)
        for b, n in zip(bars, names):
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 2, f"{b.get_height():.0f}% (n = {done[n]['n_finished']})",
                    ha="center", color=INK2)
        ax.set_ylim(0, 110)
        ax.set_ylabel("Successful prints (%)")
        ax.set_title("Success rate per mode")
        made.append(save(fig, "success_rate.png"))
    codes = collections.Counter(r["after"]["failure_code"] for r in runs if r.get("after", {}).get("failure_code"))
    if codes:
        fig, ax = plt.subplots(figsize=(6, 0.5 + 0.4 * len(codes)))
        items = codes.most_common()[::-1]
        ax.barh([c for c, _ in items], [n for _, n in items], color=COLOR["AI-off"], height=0.6)
        ax.set_xlabel("Prints")
        ax.set_title(f"Most common failure: {items[-1][0]} ({items[-1][1]} prints)")
        made.append(save(fig, "failure_pareto.png"))
    errs = [(r["before"]["mode"], a, v["mean"]) for r in scored for a, v in r["quality"].get("error_by_axis_mm", {}).items()]
    if errs:
        axes_ = sorted({a for _, a, _ in errs})
        fig, ax = plt.subplots(figsize=(6, 3.5))
        for mode in MODES:
            pts = [(axes_.index(a) + MODES.index(mode) * 0.15 - 0.15, v) for mo, a, v in errs if mo == mode]
            if pts:
                ax.scatter(*zip(*pts), color=COLOR[mode], s=36, label=mode, edgecolor=SURFACE, linewidth=1.5, zorder=3)
        ax.axhline(0, color=INK2, linewidth=1)
        ax.set_xticks(range(len(axes_)), axes_)
        ax.set_ylabel("Measured - designed (mm)")
        ax.set_title("Dimensional error per axis")
        ax.legend()
        made.append(save(fig, "dimension_error.png"))
    rated = collections.defaultdict(collections.Counter)
    for r in runs:
        kinds = {a["check_no"]: (a["command"] or "").split(" ")[0] for a in r["actions"] if a["decision"] != "no_action"}
        for x in r["ratings"]:
            if x["check_no"] in kinds:
                rated[kinds[x["check_no"]] or "other"][x["rating"]] += 1
    if rated:
        fig, ax = plt.subplots(figsize=(6, 3.5))
        left = collections.Counter()
        names = sorted(rated)
        for rating, col in RATING_COLOR.items():
            vals = [rated[n][rating] for n in names]
            ax.barh(names, vals, left=[left[n] for n in names], color=col, label=rating, edgecolor=SURFACE, linewidth=2)
            for n, v in zip(names, vals):
                left[n] += v
        ax.set_xlabel("AI actions")
        ax.set_title("Which AI actions helped")
        ax.legend(ncol=4, loc="lower right")
        made.append(save(fig, "action_ratings.png"))
    hist = {mo: [e for r in runs if r["before"]["mode"] == mo for e in temp_errors(telemetry(r["telemetry_path"]))] for mo in MODES}
    if any(hist.values()):
        fig, axs = plt.subplots(1, sum(bool(v) for v in hist.values()), figsize=(7, 3), sharey=True, squeeze=False)
        for ax, (mo, v) in zip(axs[0], [(k, v) for k, v in hist.items() if v]):
            ax.hist(v, bins=40, color=COLOR[mo])
            ax.set_title(f"{mo}: SD {statistics.pstdev(v):.2f} C", fontsize=10)
            ax.set_xlabel("Nozzle actual - target (C)")
        made.append(save(fig, "temperature_error.png"))
    for r in runs:
        rows = telemetry(r["telemetry_path"])
        if len(rows) < 10:
            continue
        rid = r["before"]["print_id"]
        t0 = int(rows[0]["t_ms"])
        tm = [(int(x["t_ms"]) - t0) / 60000 for x in rows]
        fig, (a1, a2) = plt.subplots(2, 1, figsize=(8, 5), sharex=True)
        a1.plot(tm, [float(x["noz"]) for x in rows], color=COLOR[r["before"]["mode"]], linewidth=2, label="nozzle")
        a1.plot(tm, [float(x["noz_t"]) for x in rows], color=INK2, linewidth=1, linestyle="--", label="target")
        a1.set_ylabel("Nozzle (C)")
        a2.plot(tm, [float(x["bed"]) for x in rows], color=COLOR[r["before"]["mode"]], linewidth=2)
        a2.set_ylabel("Bed (C)")
        a2.set_xlabel("Minutes from start")
        for a in r["actions"]:
            if a["decision"] != "no_action":
                x = (a["t_ms"] - t0) / 60000
                for ax in (a1, a2):
                    ax.axvline(x, color=INK, linewidth=1, linestyle=":")
                a1.annotate(a["command"] or a["decision"], (x, a1.get_ylim()[1]), fontsize=8, color=INK2, rotation=90,
                            va="top", ha="right")
        a1.set_title(f"{rid} ({r['before']['mode']}): temperatures with AI actions marked")
        a1.legend(loc="lower right")
        made.append(save(fig, f"timeline_{rid}.png"))
    return made


def report(m, made):
    lines = [f"# Analysis report", "", f"Computed {m['computed_at']} from {m['prints']} prints started ({m['runs_logged']} runs logged, including parts that never started). "
             "Built by controller/analyze.py from raw run files; do not edit by hand.", ""]
    if not m["prints"]:
        lines += ["No test prints recorded yet. Charts appear here once runs exist.", ""]
    lines += ["| Mode | Started | Finished | Success rate | Quality mean (n) | SD | MAE mm | Temp SD C | Time ratio | AI actions | Action precision |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
    for mo, v in m["by_mode"].items():
        lines.append(f"| {mo} | {v['n_started']} | {v['n_finished']} | {v['success_rate']} | {v['quality_mean']} ({v['quality_n']}) | "
                     f"{v['quality_sd']} | {v['mae_mm_mean']} | {v['temp_stability_sd_c']} | {v['print_time_ratio_mean']} | "
                     f"{v['ai_actions']} | {v['action_precision']} |")
    lines += ["", f"- AI-on vs AI-off quality: {m.get('quality_on_vs_off') or 'not enough prints (need 2+ scored per mode)'}",
              f"- Improvement: {m.get('improvement_pct', 'n/a')}%", f"- Paired comparisons: {m['paired_n']}",
              f"- Success rate Fisher exact p: {m.get('success_fisher_p', 'n/a')}", ""]
    lines += [f"![{n}]({n})" for n in made]
    with open(os.path.join(ANALYSIS, "REPORT.md"), "w") as f:
        f.write("\n".join(lines) + "\n")


def main():
    os.makedirs(ANALYSIS, exist_ok=True)
    runs = load_runs()
    m = metrics(runs)
    write_json(os.path.join(ANALYSIS, "metrics.json"), m)
    made = charts(runs, m)
    report(m, made)
    print(f"{m['prints']} prints; charts: {', '.join(made) or 'none yet'}")


if __name__ == "__main__":
    main()
