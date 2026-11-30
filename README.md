# AI 3D Print Controller

![status](https://img.shields.io/badge/status-active%20research-brightgreen)
![method](https://img.shields.io/badge/method-pre--registered-blue)
![python](https://img.shields.io/badge/python-3.11-blue)
![license](https://img.shields.io/badge/license-MIT-lightgrey)

> **The first challenge I gave the AI: make something using one of the hardest techniques in 3D printing. It did it on the first try.**

<p align="center">
  <img src="assets/towers_finished.jpg" width="46%" alt="Two translucent twisted open-lattice printed towers">
</p>

Tall, twisting, open-lattice towers with a flared open-mesh top, thin single-wall, printed in one continuous pass with no supports. That print is where this project started.

<p align="center">
  <img src="assets/towers_detail.jpg" width="40%" alt="Close-up of the printed lattice">
  &nbsp;
  <img src="assets/towers_in_machine.jpg" width="40%" alt="Both towers printing inside the machine">
</p>

Muted clips of the print live in [`assets/video/`](assets/video/).

---

## The real question

That tower proved the AI could do something hard once. The harder question: across many ordinary prints, does an AI operator make them *measurably* better, worse, or no different?

A Creality K2 Plus runs the same test part two ways, on its own, and with Claude (an AI) watching a live camera and the sensor stream and allowed to make small, bounded adjustments. Every print is measured the same way. It is built so the answer can come back "no difference," because an experiment that can only confirm what you hoped is not an experiment.

## How it works

```
   Claude (Opus)
        │  look -> decide (every 120 s)
        ▼
   Controller (Raspberry Pi)
        │  every command checked by
        ▼
   guard.py  ──►  hard limits, bounded steps
        │
        ▼
   Moonraker ──► Creality K2 Plus
        │
        ├─ 1 Hz telemetry  ─┐
        └─ camera frame / layer ─┴─► logged, then back to Claude
```

The AI never sees the printer directly. It gets a camera frame and a sensor snapshot, proposes one action, and that action only reaches the machine if it survives `guard.py`.

## The safety system

Every AI command passes through a hard-limit guard before it can touch the printer:

- Limits depend on the material, and each step is capped (nozzle plus or minus 10 C, flow plus or minus 5 percent), so the AI cannot swing settings around.
- Homing, config edits, firmware restarts, and chamber-fan commands are refused outright.
- The guard ships with a self-test that attacks it. **22 of 22 sabotage attempts were blocked.**

```
python src/guard.py --selftest
```

## Instrumentation

Every print is recorded at 1 Hz, temperatures and targets, heater power, layer, position, flow, fan, latency, and a camera frame at every layer. Below is a real telemetry trace (nozzle and bed temperature over one print), the kind of data every run produces.

<p align="center">
  <img src="assets/telemetry_example.png" width="80%" alt="Nozzle and bed temperature over one print">
</p>

## Method, in brief

- **Pre-registered.** The hypotheses, metrics, and analysis were written down and dated *before the first test print*. See [docs/METHOD.md](docs/METHOD.md).
- **Balanced order (ABBA)** to cancel out drift over a session.
- **Blind scoring.** Parts are measured and defect-scored without the scorer knowing which mode produced them.
- **Placebo check.** A "watch-only" mode where the AI looks but cannot act, to separate real effect from coincidence.
- **Fixed metrics.** Quality score, dimensional error, and failure codes were defined up front and are not changed after seeing data.

## Status

This is live research, not a finished paper. Here is exactly where it stands:

| Piece | State |
|---|---|
| Experiment design, pre-registered | Done |
| Controller, guard, telemetry, logging | Done |
| Analysis and charting code | Done |
| Baseline station record | In progress |
| Benchmark print runs and scoring | In progress |
| Results and conclusions | Not yet, by design |

Full detail in [ROADMAP.md](ROADMAP.md). No performance claims are made here until the data supports them.

## Exploration gallery

Before the controlled runs, I used the nozzle as a drawing tool to learn the machine, single-thread towers, bed drawings, and sensor studies. Not part of the experiment, but it is where the instinct for the rig came from.

<p align="center">
  <img src="assets/one_thread_tower.jpg" width="38%" alt="A tall single-thread printed tower">
  &nbsp;&nbsp;
  <img src="assets/rig.jpg" width="38%" alt="The printer and camera rig">
</p>

## Tech stack

Python (standard library for the controller, numpy / scipy / matplotlib for analysis), Klipper / Moonraker on a Creality K2 Plus, a Raspberry Pi 4 over direct Ethernet, and Claude Code as the AI operator.

## Repository layout

| Path | What it is |
|---|---|
| `src/` | A curated, clean slice of the controller: the safety guard, shared utilities, the analysis pipeline, and the self-made test models |
| `docs/` | Method write-up and system architecture |
| `assets/` | Figures and photos |

The full working system, including raw run data, lives in a private repository. This public repo is the clean face of it.

## Field note: a hardware fault Claude helped me catch

Partway in, prints kept failing with only vague printer errors. Claude started logging the filament system's feed wheel against what the controller actually commanded, and the culprit showed up fast: the CFS (the multi-spool feeder) was a shipped unit that **under-fed by 20 to 45 percent** once flow rose past a few mm³/s, and would **stall mid-print while the extruder kept turning**.

Claude wrote a set of Klipper macros to work around it on the hardware as shipped, a safer swap that holds the cutter blade through the retract so a worn cutter still makes a clean break, plus a watchdog that recovers from the CFS's own error pauses and never resumes blindly after a stall.

It is maintenance, kept out of the AI-versus-baseline results on purpose, but it is the clearest case of the AI earning its place, finding a root cause inside the machine, not just watching the print.

Detail in [docs/CFS_FIX.md](docs/CFS_FIX.md); the macros are in [src/cfs_fix.cfg](src/cfs_fix.cfg).

## Currently testing: the NIST artifact

The benchmark runs are underway, starting with the **NIST Additive Manufacturing Test Artifact**, a standard part with published dimensional tolerances. Each copy is printed in every mode and blind-measured against the engineering drawing, so quality is judged against a fixed reference rather than an opinion.

<p align="center">
  <img src="assets/nist_model.png" width="60%" alt="3D render of the NIST test artifact">
</p>

- Model: [`assets/models/NIST_test_artifact.stl`](assets/models/NIST_test_artifact.stl) (about 141 × 141 mm)
- Drawing: [`assets/models/NIST_engineering_drawing.pdf`](assets/models/NIST_engineering_drawing.pdf)

Artifact credit: Moylan, S. et al. (2014), "An Additive Manufacturing Test Artifact", *NIST Journal of Research* 119. Public domain.

---

*Built and maintained by Eodymy. Work in progress, feedback welcome.*
