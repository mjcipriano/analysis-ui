"""Trial design and clinical-study icons (added to clinical.json by clinical.py).

Slots: fill = panels, people and devices, accent = the first arm, detail = the
second arm or highlight, fill2 = paper and screens."""
import math, random

from kit import *


def build(L):
    add = fitter(L, fill="#DCE6F2", accent="#5B8DEF", detail="#F2B872", fill2="#FFFFFF", outline=SLATE)

    def person(x, y, c=A, s=1.0):
        return T(circ(0, -13, 7.5, fill=c, sw=2.2) + path("M-11,16 V5 Q-11,-4 0,-4 Q11,-4 11,5 V16Z", fill=c, sw=2.2), x, y, 0, s)

    def node(x, y, w, h=20, c=F):
        return rect(x - w / 2, y - h / 2, w, h, rx=5, fill=c, sw=2.4) + line(x - w / 2 + 8, y - 3, x + w / 2 - 8, y - 3, O, 2, stroke_opacity=.5) + line(x - w / 2 + 8, y + 4, x + w / 2 - 14, y + 4, O, 2, stroke_opacity=.5)

    add("clin_consort_flow", "CONSORT flow diagram", "participant flow enrolment allocation follow-up analysis flowchart PRISMA",
        node(80, 14, 74) + arrow(80, 24, 80, 44) + line(80, 33, 132, 33, O, 2.4) + node(160, 33, 52, 18, F2) + node(80, 56, 74) + line(80, 66, 80, 76, O, 2.4) + pline([(38, 86), (38, 76), (122, 76), (122, 86)], O, 2.4) + arrow(38, 80, 38, 92) + arrow(122, 80, 122, 92)
        + node(38, 104, 68, 20, A) + node(122, 104, 68, 20, D) + arrow(38, 114, 38, 132) + arrow(122, 114, 122, 132) + node(38, 144, 68, 20, A) + node(122, 144, 68, 20, D))
    add("clin_crossover_design", "Crossover trial design", "crossover washout period sequence within-subject",
        rect(10, 10, 64, 28, rx=6, fill=A, sw=2.6) + rect(130, 10, 64, 28, rx=6, fill=D, sw=2.6) + rect(10, 66, 64, 28, rx=6, fill=D, sw=2.6) + rect(130, 66, 64, 28, rx=6, fill=A, sw=2.6)
        + "".join(line(76, y, 128, y, O, 2.4, stroke_dasharray="4 5") for y in (24, 80)) + carrow(76, 30, 102, 40, 128, 72, O, 2.4, 8) + carrow(76, 74, 102, 64, 128, 32, O, 2.4, 8))
    add("clin_parallel_arms", "Parallel-group trial", "two arm trial treatment control allocation",
        "".join(person(x, y, F, .9) for x, y in [(14, 36), (34, 54), (14, 74)]) + carrow(48, 46, 66, 24, 90, 24, O, 2.8, 9) + carrow(48, 62, 66, 84, 90, 84, O, 2.8, 9) + "".join(person(x, 24, A, .9) + person(x, 84, D, .9) for x in (108, 132, 156)))
    add("clin_blinding", "Blinding (masked)", "double blind masking allocation concealment",
        path("M6,40 C24,14 116,14 134,40 C116,66 24,66 6,40Z", fill=F2, sw=3) + circ(70, 40, 17, fill=A, sw=2.6) + circ(70, 40, 7, fill=O, stroke=None) + line(20, 78, 120, 4, O, 9) + line(20, 78, 120, 4, D, 4))
    add("clin_inclusion_exclusion", "Eligibility screening funnel", "inclusion exclusion criteria screening enrolment cohort selection",
        "".join(person(x, y, F, .72) for x, y in [(22, 16), (46, 12), (70, 16), (94, 12), (118, 16)]) + path("M8,34 H132 L86,84 V108 H54 V84Z", fill=D, sw=2.8, fill_opacity=.55) + "".join(person(x, y, A, .72) for x, y in [(58, 134), (82, 134)]) + line(124, 66, 144, 86, O, 4) + line(144, 66, 124, 86, O, 4))
    add("clin_adverse_event", "Adverse event", "safety toxicity side effect CTCAE pharmacovigilance",
        person(40, 56, F, 2.2) + path("M104,14 L140,76 H68Z", fill=D, sw=3) + line(104, 36, 104, 54, O, 5.4) + circ(104, 66, 3.6, fill=O, stroke=None))
    add("clin_questionnaire", "Questionnaire / patient-reported outcome", "survey PRO quality of life scale assessment form",
        rect(8, 4, 104, 132, rx=8, fill=F2, sw=3) + rect(20, 14, 56, 8, rx=4, fill=A, stroke=None) + "".join("".join(circ(30 + 17 * i, y, 5.6, fill=A if i == k else F2, sw=2) for i in range(5)) + line(24, y - 13, 80, y - 13, O, 2.4, stroke_opacity=.45) for y, k in [(46, 3), (78, 1), (110, 4)]))
    add("clin_electronic_health_record", "Electronic health record", "EHR EMR medical records real world data",
        rect(6, 10, 152, 100, rx=9, fill=F, sw=3) + rect(16, 20, 132, 80, rx=4, fill=F2, sw=2) + circ(38, 42, 11, fill=A, sw=2.2) + path("M22,68 q0,-14 16,-14 q16,0 16,14Z", fill=A, sw=2.2) + "".join(line(66, y, x1, y, O, 3, stroke_opacity=.55) for y, x1 in [(34, 136), (46, 118), (58, 130)]) + pline([(24, 86), (46, 86), (54, 72), (62, 96), (70, 86), (94, 86), (100, 78), (106, 86), (140, 86)], D, 3) + path("M62,110 L56,128 H108 L102,110Z", fill=F, sw=2.6))
    add("clin_response_criteria", "Tumour response assessment", "RECIST partial complete response progression scan measurement",
        "".join(rect(x, 6, 62, 62, rx=8, fill=F, sw=2.6) + blob(x + 31, 37, r, 8, .14, 3, fill=D, sw=2.4) + line(x + 31 - r, 37, x + 31 + r, 37, A, 3) + line(x + 31 - r, 32, x + 31 - r, 42, A, 3) + line(x + 31 + r, 32, x + 31 + r, 42, A, 3) for x, r in [(4, 22), (98, 10)]) + arrow(72, 37, 92, 37, O, 3, 9))
    add("clin_endoscope", "Endoscope / colonoscopy", "endoscopy colonoscopy bronchoscopy biopsy procedure",
        tube("M40,66 C54,100 16,118 44,140 C72,160 104,124 92,102 C82,84 98,66 116,74", 11, F, 2.6) + rect(20, 16, 38, 52, rx=12, fill=D, sw=3) + circ(39, 34, 9, fill=A, sw=2.4) + rect(14, 6, 24, 14, rx=5, fill=F, sw=2.4) + rect(110, 68, 26, 15, rx=5, fill=A, sw=2.4) + "".join(line(*pol(138, 75, 6, a), *pol(138, 75, 18, a), D, 3) for a in (-35, 0, 35)))
    add("clin_cold_chain", "Cold chain shipment", "sample shipping dry ice temperature controlled logistics",
        rect(8, 40, 108, 72, rx=8, fill=F, sw=3) + rect(2, 26, 120, 18, rx=6, fill=A, sw=3) + "".join(line(*pol(62, 76, 0, a), *pol(62, 76, 22, a), A, 4) + line(*pol(62, 76, 13, a), *pol(62, 76, 21, a + 24), A, 3) + line(*pol(62, 76, 13, a), *pol(62, 76, 21, a - 24), A, 3) for a in range(0, 360, 60)) + rect(132, 14, 14, 78, rx=7, fill=F2, sw=2.6) + circ(139, 98, 13, fill=D, sw=2.6) + line(139, 52, 139, 94, D, 5))
    add("clin_multicentre_study", "Multicentre study", "sites network consortium multisite trial",
        "".join(line(80, 68, x, y, O, 2.4, stroke_dasharray="5 4") for x, y in [(26, 26), (134, 26), (26, 112), (134, 112)]) + "".join(rect(x - 18, y - 15, 36, 32, rx=3, fill=F, sw=2.4) + rect(x - 3.5, y - 11, 7, 18, fill=A, stroke=None) + rect(x - 9, y - 5.5, 18, 7, fill=A, stroke=None) for x, y in [(26, 26), (134, 26), (26, 112), (134, 112)]) + circ(80, 68, 24, fill=D, sw=2.8) + person(80, 68, F2, .95))
