# Field note: a hardware fault in the filament system

A short account of a real troubleshooting win, kept separate from the AI-versus-baseline experiment. This is printer maintenance, not a result of the study, but it is where the AI earned its place.

## The symptom

Partway through setup, prints kept failing with only vague printer errors, colour-change pauses that would not resume, under-extrusion that crept in layer by layer, and a few prints that simply stopped feeding while the extruder kept turning.

## The diagnosis

The suspect was the CFS (Creality Filament System), the multi-spool feeder. To test it, the controller began logging the CFS feed wheel against the amount of filament actually commanded, once per second.

The data showed the fault plainly:

- Above roughly 5 to 7 mm³/s of flow, the feed wheel moved **20 to 45 percent less filament than commanded**, steady under-extrusion from the feeder, not the hot end.
- On one run the wheel **stalled dead mid-print** while the extruder kept turning, with a silent pause about 110 mm later. Blindly resuming made the extruder grind roughly 670 mm with no feed.
- After a firmware restart the CFS would forget its loaded slot and print with no plastic and no alarm.

These became three logged failure codes (`F-CFS-01` swap failure, `F-CFS-02` forgotten slot, `F-CFS-03` feed stall) with dated evidence.

## The fix

The workaround is a set of Klipper macros, [`src/cfs_fix.cfg`](../src/cfs_fix.cfg), that wrap the CFS's own swap sequence on the hardware as shipped:

- **A safer swap** that parks over the chute, cools to a calibrated cut temperature, cuts repeatedly at a fixed position, and holds the blade down on the filament through the retract before releasing, so a degraded cutter still makes a clean break.
- **A recovery macro** for a failed pull-back, used automatically after a firmware restart.
- **A watchdog** that presses Retry a bounded number of times when the CFS pauses the print with its own error, and that knows never to resume blindly after a stall.

The full evidence table lives in the private working repository. The point here is simple: the AI did not just watch the print, it found a root cause inside the machine and wrote the fix.
