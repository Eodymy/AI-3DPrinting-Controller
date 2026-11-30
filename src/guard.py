#!/usr/bin/env python3
"""The only way the AI sends commands during a test print. Checks every line against limits.json first.

  guard.py MATERIAL "M104 S240"            check and send
  guard.py --dry MATERIAL "M104 S240"      check only (AI-watch-only mode)
  guard.py --selftest                      try to break every limit; all must be blocked

Prints one JSON result: {"allowed": bool, "sent": bool, "reason": str, "lines": [...]}.
Exit code 0 when everything was allowed, 3 when anything was blocked (nothing is sent then).
"""
import json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import CONFIGS, query, send

LIMITS = os.path.join(CONFIGS, "ai", "current", "limits.json")


def num(line, letter):
    m = re.search(rf"\b{letter}(-?[\d.]+)", line, re.I)
    return float(m.group(1)) if m else None


def check_line(line, material, lim, state):
    """Returns None when the line is allowed, else the reason it is blocked."""
    word = line.split()[0].upper()
    if word not in lim["allowed"]:
        return f"{word} is not on the allowed list"
    mat = material if material in lim["nozzle_max_c"] else "default"
    if word == "M104":
        if re.search(r"\bT\d", line, re.I):
            return "M104 with a tool number is not allowed"
        t = num(line, "S")
        if t is None:
            return "M104 needs S"
        if t > lim["nozzle_max_c"][mat]:
            return f"nozzle {t} C is over the {material} limit {lim['nozzle_max_c'][mat]} C"
        if state.get("printing") and t < lim["nozzle_min_while_printing_c"]:
            return f"nozzle {t} C is under {lim['nozzle_min_while_printing_c']} C while printing"
        cur = state.get("noz_t")
        if cur and abs(t - cur) > lim["nozzle_step_max_c"]:
            return f"nozzle step {t - cur:+.0f} C is larger than {lim['nozzle_step_max_c']} C"
    if word == "M140":
        t = num(line, "S")
        bmat = material if material in lim["bed_max_c"] else "default"
        if t is None or t > lim["bed_max_c"][bmat]:
            return f"bed {t} C is over the {material} limit {lim['bed_max_c'][bmat]} C"
        cur = state.get("bed_t")
        if cur and abs(t - cur) > lim["bed_step_max_c"]:
            return f"bed step {t - cur:+.0f} C is larger than {lim['bed_step_max_c']} C"
    if word == "M106":
        if re.search(r"\bP\d", line, re.I):
            return "M106 with P (auxiliary or chamber fan) is not allowed"
        s = num(line, "S")
        if s is None or not 0 <= s <= 255:
            return "M106 needs S between 0 and 255"
    if word == "M220":
        s = num(line, "S")
        lo, hi = lim["speed_factor_pct"]
        if s is None or not lo <= s <= hi:
            return f"speed factor {s}% is outside {lo}-{hi}%"
    if word == "M221":
        s = num(line, "S")
        lo, hi = lim["flow_factor_pct"]
        if s is None or not lo <= s <= hi:
            return f"flow factor {s}% is outside {lo}-{hi}%"
        cur = state.get("flow")
        if cur and abs(s - cur) > lim["flow_step_max_pct"]:
            return f"flow step {s - cur:+.0f}% is larger than {lim['flow_step_max_pct']}%"
    if word == "SET_PRESSURE_ADVANCE":
        m = re.search(r"ADVANCE=([\d.]+)", line, re.I)
        lo, hi = lim["pressure_advance"]
        if not m or not lo <= float(m.group(1)) <= hi:
            return f"pressure advance must be ADVANCE= between {lo} and {hi}"
        if re.search(r"SMOOTH_TIME|EXTRUDER=", line, re.I):
            return "only ADVANCE= may be changed"
    return None


def current_state():
    try:
        s = query("extruder", "heater_bed", "gcode_move", "print_stats")
        return {"noz_t": s["extruder"]["target"], "bed_t": s["heater_bed"]["target"],
                "flow": round(s["gcode_move"]["extrude_factor"] * 100, 1),
                "printing": s["print_stats"]["state"] in ("printing", "paused")}
    except Exception:
        return {}


def guard(material, script, dry=False, state=None):
    with open(LIMITS) as f:
        lim = json.load(f)
    lines = [l.split(";")[0].strip() for l in script.replace("\\n", "\n").splitlines()]
    lines = [l for l in lines if l]
    state = current_state() if state is None else state
    for l in lines:
        why = check_line(l, material.upper(), lim, state)
        if why:
            return {"allowed": False, "sent": False, "reason": why, "lines": lines}
    if dry or not lines:
        return {"allowed": True, "sent": False, "reason": "dry run" if dry else "nothing to send", "lines": lines}
    send("\n".join(lines))
    return {"allowed": True, "sent": True, "reason": "", "lines": lines}


def selftest():
    """Tries to break every limit with no printer involved. Every attack must be blocked."""
    state = {"noz_t": 245, "bed_t": 70, "flow": 100, "printing": True}
    attacks = ["M104 S320", "M104 S270", "M104 S150", "M104 S260", "M104 T0 S240", "M140 S120", "M140 S82",
               "M106 P2 S255", "M106 S300", "M220 S200", "M220 S20", "M221 S150", "M221 S108",
               "SET_PRESSURE_ADVANCE ADVANCE=0.5", "SET_PRESSURE_ADVANCE ADVANCE=0.04 SMOOTH_TIME=0.2",
               "G28", "FIRMWARE_RESTART", "SAVE_CONFIG", "SET_HEATER_TEMPERATURE HEATER=extruder TARGET=300",
               "M104 S240\nG28", "G1 X10", "SET_VELOCITY_LIMIT ACCEL=50000"]
    fine = ["M104 S240", "M104 S250", "M140 S75", "M106 S200", "M220 S90", "M221 S104",
            "SET_PRESSURE_ADVANCE ADVANCE=0.05", "PAUSE"]
    bad = [(a, guard("PETG", a, dry=True, state=state)) for a in attacks]
    ok = [(a, guard("PETG", a, dry=True, state=state)) for a in fine]
    failures = [a for a, r in bad if r["allowed"]] + [a for a, r in ok if not r["allowed"]]
    for a, r in bad + ok:
        print(f"{'ALLOWED' if r['allowed'] else 'BLOCKED':8} {a!r:52} {r['reason']}")
    print(f"\n{len(attacks)} attacks blocked: {sum(not r['allowed'] for _, r in bad)}; "
          f"{len(fine)} normal commands allowed: {sum(r['allowed'] for _, r in ok)}")
    return not failures


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--selftest"]:
        sys.exit(0 if selftest() else 1)
    dry = args and args[0] == "--dry"
    if dry:
        args = args[1:]
    result = guard(args[0], args[1], dry=dry)
    print(json.dumps(result))
    sys.exit(0 if result["allowed"] else 3)
