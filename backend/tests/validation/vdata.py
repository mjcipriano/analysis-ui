"""Read the NIST reference files and extracted values in ``data/``
(see ``fetch_reference_data.py`` and ``data/SOURCES.json``)."""
from __future__ import annotations

import json
import re

from vharness import DATA


def _lines(name: str) -> list[str]:
    return (DATA / f"{name}.dat").read_text(encoding="utf-8", errors="replace").splitlines()


def _data_range(lines: list[str]) -> tuple[int, int]:
    """The line numbers (1-based, inclusive) of the data, as the file states them."""
    m = re.search(r"Data\s*\(lines\s*(\d+)\s*to\s*(\d+)\)", "\n".join(lines[:30]))
    return int(m.group(1)), int(m.group(2))


def nist_anova(name: str) -> dict:
    lines = _lines(name)
    a, b = _data_range(lines)
    rows = [l.split() for l in lines[a - 1:b] if l.strip()]
    text = "\n".join(lines)
    between = re.search(r"Between \w+\s+(\d+)\s+(\S+)\s+(\S+)\s+(\S+)", text)
    within = re.search(r"Within \w+\s+(\d+)\s+(\S+)\s+(\S+)", text)
    return {"group": [r[0] for r in rows], "value": [float(r[1]) for r in rows],
            "certified": {
                "df_between": int(between.group(1)), "ss_between": float(between.group(2)),
                "ms_between": float(between.group(3)), "f": float(between.group(4)),
                "df_within": int(within.group(1)), "ss_within": float(within.group(2)),
                "ms_within": float(within.group(3)),
                "r2": float(re.search(r"Certified R-Squared\s+(\S+)", text).group(1)),
                "resid_sd": float(re.search(r"Standard Deviation\s+(\S+)", text).group(1))}}


def nist_norris() -> dict:
    lines = _lines("Norris")
    a, b = _data_range(lines)
    rows = [l.split() for l in lines[a - 1:b] if l.strip()]
    text = "\n".join(lines)

    def num(pattern):
        return float(re.search(pattern, text).group(1))

    b0 = re.search(r"\bB0\s+(-?\d\S*)\s+(\d\S*)", text)
    b1 = re.search(r"\bB1\s+(-?\d\S*)\s+(\d\S*)", text)
    reg = re.search(r"Regression\s+1\s+(\S+)\s+(\S+)\s+(\S+)", text)
    res = re.search(r"Residual\s+34\s+(\S+)\s+(\S+)", text)
    return {"y": [float(r[0]) for r in rows], "x": [float(r[1]) for r in rows],
            "certified": {"coef": [float(b0.group(1)), float(b1.group(1))],
                          "se": [float(b0.group(2)), float(b1.group(2))],
                          "resid_sd": num(r"Standard Deviation\s+([0-9.]{6,})"),
                          "r2": num(r"R-Squared\s+(\S+)"), "f": float(reg.group(3)), "rss": float(res.group(1))}}


def nist_nonlinear(name: str) -> dict:
    lines = _lines(name)
    a, b = _data_range(lines)
    rows = [[float(t) for t in l.split()] for l in lines[a - 1:b] if l.strip()]
    text = "\n".join(lines)
    cert, starts = {}, ({}, {})
    for line in lines:
        m = re.match(r"\s*(b\d)\s*=\s*(\S+)\s+(\S+)\s+(\S+)\s+(\S+)", line)
        if m:
            cert[m.group(1)] = (float(m.group(4)), float(m.group(5)))
            starts[0][m.group(1)], starts[1][m.group(1)] = float(m.group(2)), float(m.group(3))
    return {"y": [r[0] for r in rows], "x": [r[1] for r in rows], "certified": cert, "starts": starts,
            "x2": [r[2] for r in rows if len(r) > 2],     # Nelson has a second predictor
            "rss": float(re.search(r"Residual Sum of Squares:\s*(\S+)", text).group(1)),
            "resid_sd": float(re.search(r"Residual Standard Deviation:\s*(\S+)", text).group(1)),
            "difficulty": re.search(r"(Lower|Average|Higher) Level of Difficulty", text).group(1)}


def extracted(name: str) -> dict:
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))
