"""Write the drug-discovery example data (all simulated) into sample_data/.

    python scripts/make_samples_drug.py

Plate exports, a drug-combination dose matrix, concentration–time profiles and
the per-subject tables for spider and swimmer plots.  A fixed seed makes the
files reproducible.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parents[1] / "backend" / "analysis_ui" / "sample_data"
rng = np.random.default_rng(20260715)
ROWS = "ABCDEFGHIJKLMNOP"


def write(name: str, lines: list[str]) -> None:
    (OUT / name).write_text("\n".join(lines) + "\n", encoding="utf-8")


def inhibition(d, ic50, hill=1.0, top=1.0):
    return 0.0 if d <= 0 else top * d ** hill / (d ** hill + ic50 ** hill)


# ------------------------------------------------------------------ plates
def block(grid, fmt="{:.0f}") -> list[str]:
    n = len(grid[0])
    lines = ["\t".join([""] + [str(i + 1) for i in range(n)])]
    for r, row in enumerate(grid):
        lines.append("\t".join([ROWS[r]] + [fmt.format(v) for v in row]))
    return lines


def plate_dose_response():
    """Cell-viability luminescence, two compounds, 10-point 3-fold series in triplicate."""
    blank, neg, pos = 850.0, 62000.0, 3200.0
    conc = [30 / 3 ** i for i in range(10)]
    grid = [[0.0] * 12 for _ in range(8)]
    for r in range(8):
        for c in range(12):
            if r in (0, 7):
                v = rng.normal(blank, 60)
            elif c == 0:
                v = rng.normal(neg, 2600)
            elif c == 11:
                v = rng.normal(pos, 260)
            else:
                ic50, hill, top = (0.21, 1.2, 0.98) if r < 4 else (2.4, 0.9, 0.93)
                f = inhibition(conc[c - 1], ic50, hill, top)
                v = (neg - (neg - pos) * f) * rng.normal(1, 0.045)
            grid[r][c] = v
    write("plate_dose_response_96.txt",
          ["Experiment\tViability, 72 h", "Plate\tP-014", "Read type\tLuminescence (counts)", "Gain\t135", "",
           "Luminescence", *block(grid)])
    return {
        "id": "dose_response_96", "name": "96-well dose–response (two compounds)",
        "description": "Cell viability: blanks in rows A and H, vehicle in column 1, a kill control in column 12, "
                       "two compounds in triplicate as 10-point 3-fold series.",
        "file": "plate_dose_response_96.txt",
        "layout": {"format": 96, "regions": [
            {"wells": "A1:A12,H1:H12", "role": "blank"},
            {"wells": "B1:G1", "role": "negative", "name": "Vehicle"},
            {"wells": "B12:G12", "role": "positive", "name": "Kill control"},
            {"wells": "B2:D11", "role": "sample", "name": "Compound A", "unit": "µM",
             "series": {"start": 30, "factor": 3, "direction": "right"}},
            {"wells": "E2:G11", "role": "sample", "name": "Compound B", "unit": "µM",
             "series": {"start": 30, "factor": 3, "direction": "right"}},
        ]},
        "settings": {"blank": "mean", "normalise": "percent_effect"},
    }


def plate_elisa():
    """Sandwich ELISA: absorbance at 450 nm with a 620 nm reference read."""
    standards = [2000, 1000, 500, 250, 125, 62.5, 31.25]

    def od(c):
        return 0.045 + 2.85 * (c / 640.0) ** 1.15 / (1 + (c / 640.0) ** 1.15) if c > 0 else 0.045
    unknowns = [("Serum 1", 90), ("Serum 2", 210), ("Serum 3", 420), ("Serum 4", 760), ("Serum 5", 1300),
                ("Serum 6", 55), ("Serum 7", 180), ("Serum 8", 640), ("Serum 9", 980), ("Serum 10", 330),
                ("Serum 11", 150), ("Serum 12", 500), ("Control low", 100), ("Control mid", 400),
                ("Control high", 1200), ("Pool", 270)]
    a = [[0.0] * 12 for _ in range(8)]
    ref = [[rng.normal(0.041, 0.0025) for _ in range(12)] for _ in range(8)]
    for r in range(8):
        for c in (0, 1):
            a[r][c] = (od(standards[r]) if r < 7 else od(0)) * rng.normal(1, 0.035)
    wells = []
    for i, (name, conc) in enumerate(unknowns):
        r, c = i % 8, 2 + 2 * (i // 8)
        for k in (0, 1):
            a[r][c + k] = od(conc) * rng.normal(1, 0.035)
        wells.append((name, f"{ROWS[r]}{c + 1}:{ROWS[r]}{c + 2}"))
    for r in range(8):
        for c in range(6, 12):
            a[r][c] = rng.normal(0.046, 0.003)
    a450 = [[a[r][c] + ref[r][c] for c in range(12)] for r in range(8)]

    def csv_block(grid):
        lines = ["<>," + ",".join(str(i + 1) for i in range(12))]
        lines += [ROWS[r] + "," + ",".join(f"{v:.4f}" for v in row) for r, row in enumerate(grid)]
        return lines
    write("plate_elisa_96.csv",
          ["Assay,Cytokine sandwich ELISA", "Temperature,23.1", "", "Absorbance 450 nm", *csv_block(a450), "",
           "Absorbance 620 nm", *csv_block(ref)])
    regions = [{"wells": f"{ROWS[i]}1:{ROWS[i]}2", "role": "standard", "name": "Standard", "conc": s, "unit": "pg/mL"}
               for i, s in enumerate(standards)]
    regions.append({"wells": "H1:H2", "role": "blank"})
    regions += [{"wells": w, "role": "sample", "name": name} for name, w in wells]
    return {
        "id": "elisa_96", "name": "96-well ELISA standard curve",
        "description": "Seven standards and a blank in columns 1–2, sixteen unknowns in duplicate, read at 450 nm "
                       "with a 620 nm reference.",
        "file": "plate_elisa_96.csv",
        "layout": {"format": 96, "regions": regions},
        "settings": {"blank": "mean", "normalise": "none", "read": 0, "reference_read": 1, "reference": "subtract"},
    }


def plate_screen():
    """A 384-well single-concentration screen as a well list, with control columns."""
    hits = {(2, 6): 0.92, (5, 15): 0.78, (9, 3): 0.66, (11, 20): 0.88, (14, 11): 0.55}
    lines = ["Well,Signal"]
    for r in range(16):
        for c in range(24):
            if c in (0, 1):
                v = rng.normal(48000, 2300)          # vehicle
            elif c in (22, 23):
                v = rng.normal(6200, 700)            # reference inhibitor
            else:
                f = hits.get((r, c), float(np.clip(rng.normal(0.02, 0.07), -0.2, 0.3)))
                v = (48000 - (48000 - 6200) * f) * rng.normal(1, 0.035)
            lines.append(f"{ROWS[r]}{c + 1},{v:.0f}")
    write("plate_screen_384.csv", lines)
    return {
        "id": "screen_384", "name": "384-well screen (Z′)",
        "description": "Single-concentration screen as a well list: vehicle in columns 1–2, reference inhibitor in "
                       "columns 23–24, 320 test wells with a few hits.",
        "file": "plate_screen_384.csv",
        "layout": {"format": 384, "regions": [
            {"wells": "A1:P2", "role": "negative", "name": "Vehicle"},
            {"wells": "A23:P24", "role": "positive", "name": "Reference inhibitor"},
            {"wells": "A3:P22", "role": "sample", "name": "Test wells"},
        ]},
        "settings": {"blank": "none", "normalise": "percent_effect"},
    }


# ----------------------------------------------------------------- synergy
def synergy_matrix():
    """A 6 × 6 dose matrix in triplicate with a built-in interaction in the middle doses."""
    a = [0, 0.01, 0.03, 0.1, 0.3, 1]        # µM
    b = [0, 0.1, 0.3, 1, 3, 10]
    lines = ["Drug A (µM),Drug B (µM),Replicate,Inhibition (%)"]
    for k in (1, 2, 3):
        for x in a:
            for y in b:
                ea, eb = inhibition(x, 0.12, 1.3, 0.92), inhibition(y, 1.6, 1.1, 0.85)
                e = ea + eb - ea * eb
                if x > 0 and y > 0:
                    e += 0.22 * math.exp(-((math.log10(x / 0.08)) ** 2 + (math.log10(y / 0.9)) ** 2) / 0.9) * (1 - e)
                    e = min(e, 0.99)
                v = 100 * e + rng.normal(0, 2.2)
                lines.append(f"{x:g},{y:g},{k},{v:.1f}")
    write("synergy_matrix.csv", lines)


# ---------------------------------------------------------------------- PK
def pk_profiles():
    """Single 100 mg oral dose: one-compartment profiles of eight subjects, two formulations."""
    times = [0, 0.25, 0.5, 1, 1.5, 2, 3, 4, 6, 8, 12, 24]
    lines = ["Subject,Formulation,Time (h),Concentration (ng/mL),Dose (mg)"]
    for i in range(8):
        form = "Tablet" if i < 4 else "Capsule"
        ka = (1.4 if form == "Tablet" else 0.8) * math.exp(rng.normal(0, 0.25))
        cl = 9.0 * math.exp(rng.normal(0, 0.22))              # L/h
        v = 62.0 * math.exp(rng.normal(0, 0.15))              # L
        ke = cl / v
        for t in times:
            c = 100 * ka / (v * (ka - ke)) * (math.exp(-ke * t) - math.exp(-ka * t))   # mg/L
            c *= 1000 * math.exp(rng.normal(0, 0.07))                                   # ng/mL
            value = "0" if t == 0 else ("BLQ" if c < 5 else f"{c:.1f}")
            lines.append(f"S{i + 1:02d},{form},{t:g},{value},100")
    write("pk_oral.csv", lines)


# ------------------------------------------------------------------ spider
def spider():
    weeks = [0, 6, 12, 18, 24, 30, 36]
    lines = ["Subject,Arm,Week,Change from baseline (%),Status"]
    kinds = [-0.62, -0.55, -0.48, -0.4, -0.34, -0.22, -0.12, -0.05, 0.08, 0.15, 0.3, 0.45, -0.7, -0.28, 0.02, 0.22]
    for i, best in enumerate(kinds):
        arm = "Combination" if i % 2 == 0 else "Monotherapy"
        n = int(rng.integers(3, len(weeks) + 1)) if best > 0.1 else int(rng.integers(4, len(weeks) + 1))
        status = "Ongoing" if n == len(weeks) else "Off treatment"
        for k, w in enumerate(weeks[:n]):
            if k == 0:
                y = 0.0
            else:
                shape = min(1.0, k / 2.5)
                regrow = max(0, k - 4) * 0.05 if best < 0 else 0.07 * k
                y = 100 * (best * shape + regrow) + rng.normal(0, 3.5)
            lines.append(f"P{i + 1:02d},{arm},{w},{y:.1f},{status}")
    write("spider_tumour.csv", lines)


# ----------------------------------------------------------------- swimmer
def swimmer():
    lines = ["Subject,Cohort,Weeks on treatment,Response start,Progression,Adverse event,Ongoing"]
    for i in range(18):
        cohort = ["100 mg", "200 mg", "300 mg"][i % 3]
        dur = float(np.clip(rng.gamma(3.0, 7 + 3 * (i % 3)), 4, 70))
        resp = rng.uniform(5, 14) if dur > 14 and rng.random() < 0.65 else None
        ongoing = dur > 26 and rng.random() < 0.6
        prog = None if ongoing or rng.random() < 0.2 else dur
        ae = rng.uniform(2, dur) if rng.random() < 0.3 else None
        f = lambda v: "" if v is None else f"{v:.0f}"
        lines.append(f"P{i + 1:02d},{cohort},{dur:.0f},{f(resp)},{f(prog)},{f(ae)},{'yes' if ongoing else 'no'}")
    write("swimmer_trial.csv", lines)


def main():
    examples = [plate_dose_response(), plate_elisa(), plate_screen()]
    (OUT / "plate_examples.json").write_text(json.dumps(examples, ensure_ascii=False, indent=1) + "\n",
                                             encoding="utf-8")
    synergy_matrix()
    pk_profiles()
    spider()
    swimmer()
    print("written to", OUT)


if __name__ == "__main__":
    main()
