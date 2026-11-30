# Architecture

## The control loop

```
   Claude (Opus, running in Claude Code on the Pi)
        │   1. look   -> one camera frame + a sensor snapshot
        │   2. decide -> one proposed action, with a reason and a confidence
        ▼
   Controller  (Raspberry Pi 4, direct Ethernet to the printer)
        │   every proposed action is checked by
        ▼
   guard.py   -> material-aware hard limits; bounded step size;
        │        homing, config edits, firmware restarts, chamber fans refused
        ▼
   Moonraker  ->  Creality K2 Plus  (Klipper firmware)
        │
        ├─ telemetry.py : 1 Hz CSV (temps, power, layer, position, flow, fan, latency)
        └─ frames.py    : one camera frame per layer
                 │
                 └──► everything logged, then the next look begins
```

The AI has no direct line to the machine. It sees only what the controller shows it, and it can only act through the guard.

## Components

| Module | Job |
|---|---|
| `common.py` | Shared paths and printer access (the printer address comes from an environment variable or a local file, never hard-coded) |
| `guard.py` | Hard limits on every AI command, plus a self-test that tries to break them |
| `analyze.py` | Rebuilds every metric, statistic, and chart from the logged data |
| `make_models.py` | Generates the self-made test models (cube, tower, plate) and their checksums |

The full controller (run management, telemetry, per-layer frames, AI check loop, measurement sheets, risk model) lives in the private working repository. The modules here are a clean, readable slice of it.

## Design choices worth noting

- **The guard is separate from the AI.** Safety is enforced by code the AI cannot edit mid-run, not by asking the AI to behave.
- **Link latency is logged every second,** so a slow command can be told apart from a bad decision.
- **Raw files are never edited.** Everything is append-only and checksummed, so any result can be traced back to the exact inputs that produced it.
