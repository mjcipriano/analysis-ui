"""Generate the sample datasets of the circular, genomics and flow-diagram
features (deterministic) and register them in ``sample_data/index.json``
without touching the other entries.

    circadian.csv      activity onset (clock time) of 24 mice per genotype
    deseq_results.csv  differential expression table with a mean-expression column (MA plot)
    gwas_small.csv     5,000 variants on chromosomes 1–22 and X with two associated loci
    attrition.csv      CONSORT-style sample flow with two arms
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent.parent / "backend" / "analysis_ui" / "sample_data"
rng = np.random.default_rng(20261226)
new = []


def save(id, name, description, df, hint):
    df.to_csv(OUT / f"{id}.csv", index=False)
    new.append({"id": id, "name": name, "description": description, "file": f"{id}.csv", "hint": hint})


# ---- circadian: onsets cluster around midnight, so the arithmetic mean is meaningless
wt = (rng.vonmises((23.3 / 24) * 2 * np.pi - np.pi, 12.0, 24) + np.pi) / (2 * np.pi) * 24 % 24
mut = (rng.vonmises((2.4 / 24) * 2 * np.pi - np.pi, 3.0, 24) + np.pi) / (2 * np.pi) * 24 % 24
save("circadian", "Activity onset by genotype (circular)",
     "Clock time of activity onset in 24 wild-type and 24 clock-mutant mice, clustered around midnight — "
     "circular statistics, rose plot.",
     pd.DataFrame({"Mouse": [f"M{i + 1:02d}" for i in range(48)],
                   "Genotype": ["Wild type"] * 24 + ["Per2 mutant"] * 24,
                   "Activity onset (h)": np.round(np.r_[wt, mut], 2)}), "grouped")

# ---- DESeq2-like results
n = 3000
base = np.exp(rng.normal(5.2, 1.9, n))
true = np.where(rng.random(n) < 0.12, rng.normal(0, 1.6, n), 0.0)
se = 0.12 + 1.9 / np.sqrt(base + 1.0)
lfc = true + rng.normal(0, se)
z = lfc / se
from scipy import stats  # noqa: E402
p = 2 * stats.norm.sf(np.abs(z))
order = np.argsort(p)
padj = np.empty(n)
padj[order] = np.minimum.accumulate((p[order] * n / np.arange(1, n + 1))[::-1])[::-1]
padj = np.minimum(padj, 1.0)
save("deseq_results", "Differential expression results (MA plot)",
     "Mean expression, log2 fold change and adjusted P value of 3,000 genes, as produced by DESeq2 — MA plot, "
     "volcano plot.",
     pd.DataFrame({"Gene": [f"GENE{i + 1}" for i in range(n)], "baseMean": np.round(base, 2),
                   "log2FoldChange": np.round(lfc, 4), "padj": padj}), "volcano")

# ---- GWAS summary statistics
lengths = [248, 242, 198, 190, 181, 171, 159, 145, 138, 133, 135, 133, 114, 107, 102, 90, 83, 80, 58, 64, 46, 50, 156]
names = [str(i) for i in range(1, 23)] + ["X"]
m = 5000
share = np.array(lengths) / sum(lengths)
per = np.maximum((share * m).astype(int), 1)
per[0] += m - per.sum()
chrom, pos = [], []
for nm, L, k in zip(names, lengths, per):
    chrom += [nm] * k
    pos += sorted(rng.integers(10_000, L * 1_000_000, k).tolist())
chrom, pos = np.array(chrom), np.array(pos, dtype=float)
pv = rng.random(m)
for c, centre, peak, width in (("6", 31.5e6, 13.5, 1.2e6), ("11", 68.2e6, 9.2, 0.8e6), ("2", 135.0e6, 6.3, 0.6e6)):
    idx = np.flatnonzero(chrom == c)
    near = idx[np.argsort(np.abs(pos[idx] - centre))[:14]]
    pos[near] = np.sort(centre + rng.normal(0, width / 3, len(near)).round())
    d = np.abs(pos[near] - centre) / width
    pv[near] = 10 ** -(peak * np.exp(-3 * d ** 2) * rng.uniform(0.75, 1.0, len(near)) + 1.0)
o2 = np.lexsort((pos, [names.index(c) for c in chrom]))
save("gwas_small", "GWAS summary statistics (Manhattan plot)",
     "P values of 5,000 variants on chromosomes 1–22 and X with two genome-wide significant loci — "
     "Manhattan plot.",
     pd.DataFrame({"rsID": [f"rs{1000000 + i * 37}" for i in range(m)], "Chromosome": chrom[o2],
                   "Position": pos[o2].astype(int), "P value": pv[o2]}), "volcano")

# ---- sample attrition
save("attrition", "Trial flow: enrolment to analysis (flow diagram)",
     "Number of patients at each step of a two-arm trial with the reasons for exclusion — CONSORT-style "
     "flow diagram.",
     pd.DataFrame([
         {"Step": "Assessed for eligibility", "n": 248, "Excluded": None, "Reason": None, "Arm": None},
         {"Step": "Randomized", "n": 180, "Excluded": 68,
          "Reason": "Not meeting inclusion criteria (n = 41); Declined to participate (n = 19); Other reasons (n = 8)",
          "Arm": None},
         {"Step": "Allocated to treatment", "n": 90, "Excluded": None, "Reason": None, "Arm": "Treatment"},
         {"Step": "Completed follow-up", "n": 82, "Excluded": 8,
          "Reason": "Lost to follow-up (n = 5); Withdrew consent (n = 3)", "Arm": "Treatment"},
         {"Step": "Analyzed", "n": 80, "Excluded": 2, "Reason": "Protocol violation (n = 2)", "Arm": "Treatment"},
         {"Step": "Allocated to placebo", "n": 90, "Excluded": None, "Reason": None, "Arm": "Placebo"},
         {"Step": "Completed follow-up", "n": 85, "Excluded": 5, "Reason": "Lost to follow-up (n = 5)",
          "Arm": "Placebo"},
         {"Step": "Analyzed", "n": 85, "Excluded": None, "Reason": None, "Arm": "Placebo"},
     ]), "grouped")

path = OUT / "index.json"
index = json.loads(path.read_text(encoding="utf-8"))
have = {e["id"] for e in index}
index += [e for e in new if e["id"] not in have]
path.write_text(json.dumps(index, indent=1, ensure_ascii=False), encoding="utf-8")
print(len(new), "samples written;", len(index), "in the index")
