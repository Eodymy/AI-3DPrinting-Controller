# Method

A short, plain account of how the experiment is run. The full pre-registration lives in the private working repository and was dated before the first test print.

## Question and hypotheses

Does an AI operator, watching a live camera and the sensor stream and allowed to make small bounded adjustments, change the measured quality of a 3D print compared with the printer running on its own?

The design treats "no measurable difference" as a real, reportable outcome.

## Modes

- **AI-off.** The printer runs the sliced file with no intervention.
- **Watch-only (placebo).** The AI observes and logs decisions but cannot send commands. This separates a real effect from coincidence and from the act of observing.
- **AI-on.** The AI observes and may send one bounded command per check, every 120 seconds, each filtered by the safety guard.

## Controls against bias

- **Balanced order (ABBA).** Modes are interleaved so slow drift over a session cancels out instead of favouring one mode.
- **Blind scoring.** Parts are measured and defect-scored without the scorer knowing which mode produced them.
- **Fixed metrics.** The quality score, dimensional-error measures, and failure codes were defined before any data was collected and are not revised afterward.
- **Versioning.** Firmware, slicer, and AI-controller configurations are snapshotted and checksummed with every print, so a result can always be traced to the exact setup that produced it.

## What is measured

Per print: a composite quality score, dimensional error per axis against the model, defect counts against a fixed code list, success or failure with a coded reason, and the full 1 Hz telemetry trace. Every AI action is logged with its before and after values, reason, confidence, and response time, and later rated.

## Analysis

Fixed before data: quality compared across modes with confidence intervals, success rate with sample sizes shown, dimensional error per axis, a failure Pareto, and per-print timelines with AI actions marked. The sample size needed for a meaningful comparison was estimated up front.
