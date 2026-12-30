"""More organs, including the mouse brain and embryo (added to anatomy.json by
b/gen_anat.py).

Slots: fill = the organ, accent = the highlighted part or vessels, detail =
pale interiors, fill2 = a second structure (veins, ducts)."""
import math, random

from kit import *


def build(L):
    add = fitter(L, fill="#F4B8A8", accent="#D1495B", detail="#F9E0CF", fill2="#7FA6D9", outline=SLATE)
    fold = lambda d, w=2.4, op=.55: stroke(d, O, w, stroke_opacity=op)
    # ---------------------------------------------------------------- brain
    add("organ_mouse_brain", "Mouse brain (dorsal)", "rodent brain top view olfactory bulb cortex cerebellum neuroscience",
        ell(38, 18, 13, 18, fill=F, sw=2.6) + ell(62, 18, 13, 18, fill=F, sw=2.6)
        + path("M50,30 C26,30 8,56 8,84 C8,104 22,112 34,108 C42,106 48,100 50,96 C52,100 58,106 66,108 C78,112 92,104 92,84 C92,56 74,30 50,30Z", fill=F, sw=2.8)
        + line(50, 30, 50, 96, O, 2.2) + path("M22,112 C24,100 40,100 50,106 C60,100 76,100 78,112 C82,130 68,138 50,138 C32,138 18,130 22,112Z", fill=D, sw=2.8)
        + "".join(fold("M%s,%s q22,8 %s,0" % (28, y, 44), 1.8) for y in (112, 120, 128)) + rect(42, 136, 16, 20, rx=5, fill=F, sw=2.4), detail="#F6D7B0")
    add("organ_mouse_brain_sagittal", "Mouse brain (sagittal)", "rodent brain section olfactory bulb hippocampus cerebellum thalamus stereotaxic",
        path("M6,62 C4,52 16,46 28,50 C38,22 74,10 108,18 C128,22 140,34 144,42 C164,34 190,42 190,64 C190,84 172,94 156,88 C150,98 176,104 190,104 V116 C160,116 136,104 122,96 C100,104 62,100 44,82 C34,76 26,72 18,74 C10,74 7,70 6,62Z", fill=F, sw=2.8)
        + path("M40,54 C54,34 98,26 124,40 C100,40 70,44 40,54Z", fill=D, sw=2) + stroke("M70,56 C86,40 118,44 116,60 C114,72 98,68 102,60", A, 7) + ell(84, 76, 20, 12, fill=D, sw=2)
        + "".join(fold("M%s,%s q%s,%s %s,%s" % p_, 2) for p_ in [(150, 48, 14, 4, 34, 8), (146, 58, 18, 2, 40, 12), (148, 70, 16, 4, 30, 14)]) + circ(20, 62, 6, fill=D, sw=1.8))
    add("organ_cerebellum", "Cerebellum", "hindbrain motor coordination folia arbor vitae",
        blob(64, 46, 58, 14, .04, 3, fill=F, sw=2.8, ry=40) + "".join(stroke("M64,82 Q%s %s" % (P(*pol(64, 50, 22, a)), P(*pol(64, 50, 40, a))), D, 8) + "".join(stroke("M%s L%s" % (P(*pol(64, 50, 28, a)), P(*pol(64, 50, 36, a + d))), D, 4) for d in (-18, 18)) for a in (170, 215, 270, 325, 10)) + stroke("M64,86 V66", D, 11) + rect(54, 82, 20, 22, rx=6, fill=D, sw=2.4), detail="#FFF3E6")
    add("organ_brainstem", "Brainstem", "midbrain pons medulla oblongata",
        path("M30,10 C46,2 70,4 80,16 C84,26 76,34 80,42 C98,50 100,78 82,88 C74,96 72,112 72,134 H48 C48,116 50,102 44,92 C26,84 24,56 40,44 C44,36 24,26 30,10Z", fill=F, sw=2.8) + fold("M38,44 C54,50 68,50 80,42") + fold("M44,92 C56,98 70,96 82,88") + fold("M42,56 q22,8 46,2", 1.6) + fold("M40,68 q24,10 52,2", 1.6) + fold("M60,96 V132", 1.8) + ell(58, 22, 12, 8, fill=D, sw=2))
    add("organ_pituitary", "Pituitary gland", "hypothalamus hypophysis endocrine hormones anterior posterior",
        path("M8,4 C34,18 90,18 116,4 V26 C96,36 76,34 68,44 V66 H56 V44 C48,34 28,36 8,26Z", fill=D, sw=2.6) + path("M60,62 C40,58 18,70 22,92 C26,110 50,112 58,102 C66,90 66,74 60,62Z", fill=F, sw=2.8) + path("M62,64 C78,58 100,68 100,88 C100,104 78,112 62,100 C68,90 68,74 62,64Z", fill=A, sw=2.8), accent="#E9B44C")
    # ---------------------------------------------------------------- digestive
    add("organ_esophagus", "Oesophagus", "esophagus gullet Barrett digestive",
        path("M44,6 H68 C66,40 74,70 68,104 C66,116 80,120 100,116 C118,112 124,132 108,146 C86,162 42,152 40,128 C38,108 50,96 46,72 C44,48 46,26 44,6Z", fill=F, sw=2.8) + fold("M52,10 C54,44 58,70 52,108") + fold("M60,10 C60,44 66,70 60,106") + fold("M50,130 q20,20 52,6"))
    add("organ_gallbladder", "Gallbladder and bile duct", "biliary bile liver cholangiocarcinoma gallstone",
        tube("M40,4 C46,22 62,26 68,44 C74,62 66,88 84,106 C92,112 102,110 110,108", 9, F2, 2.2) + tube("M68,44 C56,46 46,52 40,60", 8, F2, 2.2) + path("M44,56 C28,52 6,78 8,104 C10,126 30,130 40,116 C52,100 58,68 44,56Z", fill=F, sw=2.8) + circ(26, 108, 6, fill=A, sw=2) + circ(36, 98, 4.4, fill=A, sw=2), fill="#9DBF6A", fill2="#B7D18A", accent="#E9B44C")
    add("organ_duodenum_pancreas", "Duodenum with pancreas", "small intestine pancreatic duct proximal gut",
        tube("M118,14 C66,0 22,18 22,56 C22,94 46,112 90,104 C108,100 118,112 112,126", 22, F, 2.8) + path("M38,56 C46,40 66,46 80,52 C100,60 128,42 150,48 C160,54 150,68 136,66 C116,66 102,80 84,80 C66,90 34,84 38,56Z", fill=D, sw=2.8) + stroke("M36,60 C60,66 90,68 144,56", A, 4) + "".join(circ(x, y, 3, fill=D, sw=1.2) for x, y in [(58, 56), (72, 74), (92, 64), (114, 58)]), detail="#F3D48B", accent="#C98A3D")
    add("organ_appendix_cecum", "Caecum and appendix", "cecum appendix ileum colon junction",
        path("M54,6 H92 V76 C92,104 76,114 60,110 C42,106 40,88 46,76 C50,68 54,62 54,48Z", fill=F, sw=2.8) + tube("M54,52 C40,48 28,42 8,46", 16, F, 2.6) + tube("M56,108 C54,126 66,134 58,148", 9, A, 2.4) + "".join(fold("M58,%s q14,6 32,0" % y) for y in (22, 40, 58)), accent="#E88B8B")
    add("organ_rectum", "Rectum and anus", "colorectal distal bowel",
        path("M44,6 H80 C78,30 98,44 96,70 C94,90 78,96 74,112 C72,122 74,130 78,136 H50 C54,128 54,120 50,110 C44,94 30,84 30,68 C30,42 48,32 44,6Z", fill=F, sw=2.8) + fold("M38,48 q28,10 52,0") + fold("M32,70 q30,10 62,0") + fold("M58,112 V134", 1.8) + fold("M68,112 V134", 1.8))
    add("organ_tongue", "Tongue", "taste buds papillae oral cavity",
        path("M28,6 H92 C100,40 108,70 96,100 C86,128 70,136 60,136 C50,136 34,128 24,100 C12,70 20,40 28,6Z", fill=F, sw=2.8) + fold("M60,28 V116", 3) + "".join(circ(x, y, 3, fill=D, sw=1.3) for x, y in [(36, 30), (48, 22), (72, 22), (84, 30), (40, 48), (80, 48), (34, 68), (86, 68), (46, 70), (74, 70), (40, 92), (80, 92), (50, 112), (70, 112)]) + "".join(circ(x, 14, 5, fill=A, sw=1.6) for x in (42, 60, 78)), fill="#F28B94", detail="#F9C6C9")
    add("organ_salivary_gland", "Salivary gland", "saliva parotid submandibular exocrine acini",
        tube("M110,40 C90,44 78,54 62,58 M80,50 C76,34 64,28 52,28 M70,56 C66,74 56,82 44,86", 8, D, 2.2) + "".join(circ(x, y, r, fill=F, sw=2.4) + circ(x, y, r * .35, fill=A, sw=1.4) for x, y, r in [(44, 22, 15), (26, 36, 13), (46, 48, 12), (34, 74, 14), (22, 94, 12), (48, 98, 15), (64, 82, 11), (20, 60, 11)]))
    # ---------------------------------------------------------------- airway, vessels, urogenital, lymphoid
    add("organ_trachea_bronchi", "Trachea and bronchi", "airway bronchial tree windpipe respiratory",
        tube("M70,8 V66 L42,94 L34,128 M70,66 L98,94 L106,128 M42,94 L14,110 M98,94 L126,110", 15, F, 2.8) + "".join(line(62, y, 78, y, O, 3, stroke_opacity=.55) for y in (18, 30, 42, 54)) + path("M54,4 H86 L80,16 H60Z", fill=A, sw=2.4), fill="#F6D7B0")
    add("organ_prostate", "Prostate", "male reproductive urethra seminal vesicle prostate cancer",
        path("M26,4 C10,14 34,22 44,40 M114,4 C130,14 106,22 96,40", fill=N, sw=2.4) + blob(30, 26, 18, 9, .18, 3, fill=D, sw=2.4, ry=12) + blob(110, 26, 18, 9, .18, 8, fill=D, sw=2.4, ry=12) + path("M70,34 C104,30 122,52 112,78 C102,104 84,110 70,104 C56,110 38,104 28,78 C18,52 36,30 70,34Z", fill=F, sw=2.8) + tube("M70,14 V128", 9, A, 2.2) + fold("M50,52 q-12,22 6,40") + fold("M90,52 q12,22 -6,40"), accent="#E9B44C")
    add("organ_tonsil_lymphoid", "Tonsil / lymphoid tissue", "tonsil Peyer patch MALT mucosal lymphoid follicles",
        path("M6,40 C20,30 28,52 40,44 C52,30 60,56 72,46 C86,30 92,56 104,44 C116,32 126,46 138,40 V112 H6Z", fill=F, sw=2.8) + "".join(circ(x, y, 19, fill=D, sw=2.4) + circ(x, y, 9, fill=A, sw=1.8) for x, y in [(34, 80), (76, 84), (116, 80)]), accent="#9A8FD6", detail="#E6DAF5")
    add("organ_lymphatic_vessel", "Lymphatic vessel", "lymph valve drainage afferent lymphangiogenesis",
        path("M4,30 C24,30 30,22 46,22 C62,22 66,32 74,32 C82,32 90,22 106,22 C122,22 130,30 164,30 V70 C130,70 122,78 106,78 C90,78 82,68 74,68 C66,68 62,78 46,78 C30,78 24,70 4,70Z", fill=F, sw=2.8, fill_opacity=.75) + "".join(stroke("M%s,32 Q%s,40 %s,50 M%s,68 Q%s,60 %s,50" % (x, x + 12, x + 20, x, x + 12, x + 20), O, 3) for x in (68, 130)) + "".join(circ(x, y, 7, fill=A, sw=1.8) for x, y in [(26, 46), (44, 60), (106, 44), (100, 62)]) + arrow(16, 92, 150, 92, O, 3, 10), fill="#CFE8DB", accent="#9A8FD6")
    add("organ_artery_vein", "Artery and vein", "blood vessels circulation arterial venous pair",
        "".join(rect(x, 14, 36, 100, rx=4, fill=c, sw=2.8) + ell(x + 18, 14, 18, 8, fill=D, sw=2.6) + ell(x + 18, 14, r_, r_ * .45, fill=c, sw=2) for x, c, r_ in [(12, A, 7), (68, F2, 12)]) + arrow(30, 46, 30, 94, O, 3.4, 10) + arrow(86, 94, 86, 46, O, 3.4, 10))
    add("organ_aorta_arch", "Aortic arch", "aorta great vessels aneurysm cardiovascular",
        tube("M36,150 V64 C36,10 118,10 118,64 V150", 26, A, 2.8) + "".join(tube(d, 10, A, 2.6) for d in ["M58,28 L50,2", "M78,22 V0", "M98,30 L108,4"]) + circ(77, 46, 0.1, fill=N, stroke=None) + stroke("M36,146 V66 C36,20 90,14 108,38", D, 3, stroke_opacity=.8), accent="#D1495B")
    # ---------------------------------------------------------------- skeleton and embryo
    add("organ_skull", "Skull", "cranium head bone craniofacial",
        path("M64,6 C28,6 8,32 10,62 C10,78 18,86 26,90 V104 C26,112 34,116 40,114 V122 H88 V114 C94,116 102,112 102,104 V90 C110,86 118,78 118,62 C120,32 100,6 64,6Z", fill=D, sw=2.8) + ell(42, 66, 15, 16, fill=O, stroke=None) + ell(86, 66, 15, 16, fill=O, stroke=None) + path("M64,80 L56,96 Q64,100 72,96Z", fill=O, stroke=None) + "".join(line(x, 106, x, 121, O, 2.4) for x in (52, 64, 76)), detail="#F5EFE0")
    add("organ_vertebra", "Vertebra", "spine bone spinal column disc",
        "".join(path("M%s h56 q-7,12 0,24 h-56 q7,-12 0,-24Z" % P(14, y), fill=D, sw=2.8) + path("M%s l26,6 q6,6 -2,10 l-24,-4Z" % P(68, y + 6), fill=D, sw=2.6) for y in (6, 46, 86)) + "".join(ell(42, y, 30, 7, fill=F2, sw=2.4) for y in (38, 78)), detail="#F5EFE0", fill2="#9AC0E8")
    add("organ_ribcage", "Rib cage", "thorax ribs sternum chest",
        "".join(stroke("M70,%s C%s,%s %s,%s %s,%s" % (y, 70 + sx * 34, y - 14, 70 + sx * (62 + i * 1.5), y, 70 + sx * (52 + i * 2), y + 24), O, 10) + stroke("M70,%s C%s,%s %s,%s %s,%s" % (y, 70 + sx * 34, y - 14, 70 + sx * (62 + i * 1.5), y, 70 + sx * (52 + i * 2), y + 24), D, 5.4) for i, y in enumerate((24, 44, 64, 84, 104)) for sx in (-1, 1)) + rect(63, 14, 14, 100, rx=7, fill=D, sw=2.6), detail="#F5EFE0")
    add("organ_long_bone_section", "Long bone (section)", "femur marrow cortical trabecular growth plate",
        path("M24,12 C4,8 4,36 22,40 C34,48 32,130 22,138 C4,142 4,170 24,166 C34,176 44,166 44,162 C44,166 54,176 64,166 C84,170 84,142 66,138 C56,130 54,48 66,40 C84,36 84,8 64,12 C54,2 44,12 44,16 C44,12 34,2 24,12Z", fill=D, sw=2.8) + path("M36,42 C34,70 34,110 36,136 H52 C54,110 54,70 52,42Z", fill=A, sw=2.2) + "".join(circ(x, y, 3.6, fill=F, sw=1.2) for x, y in [(22, 22), (34, 30), (52, 20), (62, 28), (44, 32), (24, 152), (38, 148), (54, 154), (64, 148)]) + fold("M14,38 q30,12 60,0", 2.4) + fold("M14,140 q30,-12 60,0", 2.4), detail="#F5EFE0", accent="#E9B44C")
    add("organ_mouse_embryo", "Mouse embryo", "embryo E10.5 development limb bud somites embryology",
        path("M74,8 C102,6 118,26 114,48 C112,60 100,62 94,58 C92,70 104,76 108,92 C114,120 92,142 62,138 C38,134 22,116 26,96 C28,84 38,80 46,86 C54,94 46,102 52,108 C62,116 74,106 70,92 C66,78 44,64 40,48 C36,24 52,10 74,8Z", fill=F, sw=2.8) + circ(92, 34, 7, fill=O, stroke=None) + ell(70, 66, 11, 7, fill=D, sw=2.2) + ell(58, 118, 11, 7, fill=D, sw=2.2) + "".join(circ(*p_, 4.6, fill=D, sw=1.4) for p_ in [(48, 36), (46, 48), (52, 60), (62, 76), (80, 100), (86, 112), (78, 124), (64, 128), (48, 124)]) + blob(78, 84, 9, 8, .1, 2, fill=A, sw=2), accent="#D1495B")
    plate = lambda a, y: T(path("M2,30 C20,30 26,%s 40,%s C54,%s 60,30 78,30 V52 C60,52 52,%s 40,%s C28,%s 20,52 2,52Z" % (a, a, a, a + 18, a + 18, a + 18), fill=F, sw=2.6), 0, y)
    crest = lambda pts: "".join(circ(x, y, 5, fill=F2, sw=1.6) for x, y in pts)
    add("organ_neural_tube", "Neural tube formation", "neurulation neural crest notochord embryo development",
        plate(40, 0) + crest([(30, 26), (50, 26)]) + circ(40, 72, 8, fill=A, sw=2.2) + arrow(40, 86, 40, 98, O, 3, 7) + plate(58, 76) + crest([(26, 102), (54, 102)]) + circ(40, 162, 8, fill=A, sw=2.2) + arrow(40, 176, 40, 188, O, 3, 7)
        + circ(40, 228, 28, fill=F, sw=2.6) + circ(40, 228, 12, fill=D, sw=2.4) + circ(40, 268, 8, fill=A, sw=2.2) + crest([(28, 194), (52, 194)]))
    add("organ_somites", "Somites", "segmentation clock paraxial mesoderm development",
        path("M58,6 C70,6 72,14 72,26 V150 C72,158 66,160 64,160 C62,160 56,158 56,150 V26 C56,14 46,6 58,6Z", fill=D, sw=2.4) + "".join(rect(x, 34 + 22 * i, 30, 19, rx=8, fill=F, sw=2.6) for i in range(5) for x in (22, 76)) + rect(24, 146, 26, 16, rx=7, fill=A, sw=2.2, fill_opacity=.55) + rect(78, 146, 26, 16, rx=7, fill=A, sw=2.2, fill_opacity=.55))
