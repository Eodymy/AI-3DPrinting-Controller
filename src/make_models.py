#!/usr/bin/env python3
"""Writes the self-made test models and the model checksum list in 02_models/.

  make_models.py

Self-made models (binary STL, millimetres, sitting on Z=0, centred on X=0 Y=0):
  cube/cube_20mm.stl          20 x 20 x 20 mm calibration cube (plain; no axis letters)
  tower/tower_10x10x150.stl   10 x 10 x 150 mm tall thin tower
  plate/plate_150x150x3.stl   150 x 150 x 3 mm flat plate
"""
import glob, os, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import MODELS, sha256, stamp


def box(sx, sy, sz):
    x, y = sx / 2, sy / 2
    v = [(-x, -y, 0), (x, -y, 0), (x, y, 0), (-x, y, 0), (-x, -y, sz), (x, -y, sz), (x, y, sz), (-x, y, sz)]
    faces = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
             (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)]
    return [(v[a], v[b], v[c]) for a, b, c in faces]


def normal(t):
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = t
    ux, uy, uz, wx, wy, wz = bx - ax, by - ay, bz - az, cx - ax, cy - ay, cz - az
    n = (uy * wz - uz * wy, uz * wx - ux * wz, ux * wy - uy * wx)
    l = sum(c * c for c in n) ** 0.5 or 1
    return tuple(c / l for c in n)


def write_stl(path, tris, name):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(name.encode()[:80].ljust(80, b" "))
        f.write(struct.pack("<I", len(tris)))
        for t in tris:
            f.write(struct.pack("<3f", *normal(t)))
            for p in t:
                f.write(struct.pack("<3f", *p))
            f.write(b"\0\0")


def main():
    write_stl(os.path.join(MODELS, "cube", "cube_20mm.stl"), box(20, 20, 20), "cube 20 mm, AI-3DPrinting")
    write_stl(os.path.join(MODELS, "tower", "tower_10x10x150.stl"), box(10, 10, 150), "tower 10x10x150 mm, AI-3DPrinting")
    write_stl(os.path.join(MODELS, "plate", "plate_150x150x3.stl"), box(150, 150, 3), "plate 150x150x3 mm, AI-3DPrinting")
    rows = ["file,sha256,bytes,recorded"]
    for p in sorted(glob.glob(os.path.join(MODELS, "*", "*"))):
        if p.endswith((".stl", ".STL", ".zip", ".pdf", ".xlsx")):
            rows.append(f"{os.path.relpath(p, MODELS)},{sha256(p)},{os.path.getsize(p)},{stamp()}")
    with open(os.path.join(MODELS, "model_checksums.csv"), "w") as f:
        f.write("\n".join(rows) + "\n")
    print("\n".join(rows))


if __name__ == "__main__":
    main()
