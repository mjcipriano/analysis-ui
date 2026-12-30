"""Further engineered formats, CAR designs and conjugates, drawn with the domain
kit of antibodies.py (which calls build(globals()) before saving)."""


def build(k):
    globals().update(k)
    KIH = dict(kih="knob")

    def whole(c, id, name, kw, **cols):
        fin(c, id, name, kw, **cols)

    # ------------------------------------------------------------ more bispecific architectures
    simple("ab_bs_seed", "Bispecific IgG, strand-exchange Fc (SEED)", "SEEDbody strand exchange engineered domain CH3 heterodimer IgA IgG chimeric 1+1",
           Rarm=FABB, fck=dict(marks={(1, "l"): "split:fill2", (1, "r"): "split:accent"}))
    simple("ab_bs_tcr_constant", "Bispecific IgG with TCR constant domains", "TCR Calpha Cbeta replaces CH1 CL correct light chain pairing 1+1 knobs-into-holes",
           Rarm=fablv(A, cc=F2), fck=KIH)

    def fab_c(col, sides):
        def f(c, r):
            for sd in sides:
                arm(c, cterm(c, r, sd, ang=(204 if sd == "l" else 156), drop=8), fablv(col))
        return f
    simple("ab_igg_fab_c", "IgG-Fab (C-terminal Fab)", "IgG Fab fusion appended heavy chain C-terminus trivalent bispecific 2+1", post=fab_c(A, "l"), fck=KIH)
    simple("ab_igg_fab_2p2", "IgG-Fab2 (C-terminal Fabs)", "IgG Fab fusion tetravalent 2+2 appended C-terminus bispecific", post=fab_c(A, "lr"), hinge=10)

    def scfab_arm(col):
        def f(c, fr):
            a = arm(c, fr, fablv(col))
            c.curve([a["l_bot"], fr.pt(-5, K + 7), fr.pt(a["top"] * .5, K + 13), fr.pt(a["top"] + 6, K * .85), fr.pt(a["top"] + 6, K * .25), a["h_top"]], LW)
            return a
        return f
    simple("ab_scfab_igg", "Single-chain Fab IgG (scFab)", "scFab single chain Fab linker light chain fused to heavy chain correct pairing bispecific",
           Larm=scfab_arm(F), Rarm=scfab_arm(A), fck=KIH, ang=40)
    c = Cv(); a = arm(c, Fr(0, 0), fablv(F))
    c.curve([a["l_bot"], (K + 6, 6), (K + 15, -H), (K * .85, -2 * H - 8), (K * .2, -2 * H - 8), a["h_top"]], LW)
    fin(c, "ab_scfab", "Single-chain Fab (scFab)", "scFab single chain Fab linker display format fragment")

    def cross_arm(c, fr):
        a = arm(c, fr, fablv(F))
        u = a["top"]
        c.line(fr.pt(u - .4, 0), fr.pt(u + 6.4, K)); c.line(fr.pt(u - .4, K), fr.pt(u + 6.4, 0))
        fr2 = fr.at(u + 6)
        c.dom(fr2, H / 2, 0, A, LOP); c.dom(fr2, H / 2, K, A, 1)
        return dict(a, top=u + 6 + H)
    simple("ab_codv_ig", "Crossover dual-variable IgG (CODV-Ig)", "CODV Ig crossed variable domains tetravalent bispecific 2+2 dual variable", Larm=cross_arm, Rarm=cross_arm)

    def zipper(c, r):
        for side, sx, col in (("bot_l", 1, F), ("bot_r", -1, A)):
            x, y = r["fc"][side]
            c.curve([(x, y - 1), (x + sx * 1, y + 5)], LW)
            pts = [(x + sx * (1 + 5 * (i % 2)), y + 5 + 5 * i) for i in range(6)]
            c.curve(pts, 3.6, "mid", O, t=1.0); c.curve(pts, 2.0, "front", col, t=1.0)
    simple("ab_bs_leucine_zipper", "Bispecific IgG, leucine-zipper assembly", "LUZ-Y Fos Jun leucine zipper heterodimerisation C-terminal coiled coil 1+1", Rarm=FABB, post=zipper)

    simple("ab_vhh_fc", "VHH-Fc (nanobody-Fc)", "nanobody Fc fusion single domain antibody bivalent heavy chain only",
           Larm=lambda c, fr: vhh(c, fr, F), Rarm=lambda c, fr: vhh(c, fr, F), hinge=12)
    simple("ab_vhh_fc_bispecific", "Bispecific VHH-Fc", "bispecific nanobody Fc heterodimer 1+1 single domain knobs-into-holes",
           Larm=lambda c, fr: vhh(c, fr, F), Rarm=lambda c, fr: vhh(c, fr, A), hinge=12, fck=KIH)

    def tandem_vhh_arm(c, fr):
        vhh(c, fr, A); c.line(fr.pt(H - .4, 0), fr.pt(H + 4.9, 0)); return vhh(c, fr.at(H + 4.5, 0), F)
    simple("ab_tandem_vhh_fc", "Tandem VHH-Fc (2+2)", "biparatopic tetravalent nanobody Fc fusion bispecific tandem", Larm=tandem_vhh_arm, Rarm=tandem_vhh_arm, hinge=12)

    c = Cv(); r = igg(c, Larm=FAB, Rarm=FABB, fck=KIH, ang=30)
    pl = r["L"]["fr"].pt(r["L"]["top"] + 5, K / 2); pr = r["R"]["fr"].pt(r["R"]["top"] + 5, K / 2)
    c.shape([(pl[0] - 8, pl[1] - 3), (pl[0], pl[1] + 1), (0, pl[1] - 9), (pr[0], pr[1] + 1), (pr[0] + 8, pr[1] - 3), (pr[0] + 2, pr[1] - 17), (0, pl[1] - 22), (pl[0] - 2, pl[1] - 17)], fill=F2)
    fin(c, "ab_biparatopic", "Biparatopic antibody on its antigen", "biparatopic two epitopes same antigen bispecific HER2 clustering 1+1")

    c = Cv(); r = igg(c, Larm=FAB, Rarm=FAB, hinge=9)
    for side, ang in (("l", 205), ("r", 155)):
        fr = cterm(c, r, side, ang=ang, drop=9)
        c.dom(fr, H / 2, 0, F2, 1, None, h=H); c.dom(fr, H * 1.5 + 1.2, 0, F2, LOP)
    fin(c, "ab_ligand_trap_fusion", "Antibody-ligand trap fusion", "bifunctional antibody TGF-beta trap receptor ectodomain fused anti-PD-L1 Fc C-terminus")

    c = Cv(); r = fc(c, 0, 0, kih="knob")
    for side, sx in (("top_l", -1), ("top_r", 1)):
        x, y = r[side]; q = (x + sx * 9, y - 13); c.line((x, y + 1), q)
        if sx < 0: cyto(c, q[0] - 3, q[1] - 7, 10, F2)
        else: c.dom(Fr(q[0] + 1, q[1] + 1, 36), H / 2, 0, A, 1)
    fin(c, "ab_fc_cytokine_receptor", "Cytokine–receptor Fc heterodimer", "IL-15 superagonist sushi domain Fc heterodimer cytokine complex")
    c = Cv(); r = igg(c, Larm=FAB, Rarm=None, fck=KIH)
    q = (r["PR"][0] + 9, r["PR"][1] - 12); c.line((r["PR"][0], r["PR"][1] - 1.5), q); cyto(c, q[0] + 4, q[1] - 7, 11, F2)
    fin(c, "ab_one_arm_cytokine", "One-armed immunocytokine", "monovalent antibody cytokine fusion cis-targeted IL-2 mutein knobs-into-holes")

    # TCR-based T-cell engager
    c = Cv()
    for x, op in ((0, 1), (K, LOP)):
        c.dom(Fr(x, 0), H / 2, 0, D, op); c.dom(Fr(x, 0), H * 1.5 + 1.6, 0, F, op)
    c.tick((W / 2 - 1.2, -4), (K - W / 2 + 1.2, -4), 1.6, "front")
    c.line((0, -2 * H - 1.6), (-9, -2 * H - 10))
    scfv(c, Fr(-9, -2 * H - 10, -38, -1), A)
    fin(c, "ab_tcr_engager", "TCR-based T-cell engager", "soluble TCR anti-CD3 scFv fusion pMHC intracellular target bispecific")

    c = Cv()
    f1 = Fr(K, 0, 0, -1); scfv(c, f1, F); f2 = Fr(K + W + 8, 0, 0, 1); scfv(c, f2, A)
    c.curve([(K, 1), (K + 2, -5.5), (K + (W + 8) / 2, -7), (K + W + 6, -5.5), (K + W + 8, 1)], LW)
    xm = K + W + 8 + K / 2
    c.curve([(K + W + 8 + K, -H), (K + W + 8 + K + 9, -H - 8), (xm + 10, -H - 17), (xm + 2, -H - 14)], LW)
    c.rect(xm - 12, -H - 13, 24, 9, rx=4.5, fill=F2)
    star(c, xm + 12, -H - 18, 5.4, D, 6, "front")
    fin(c, "ab_masked_engager", "Masked T-cell engager", "conditionally activated protease cleavable mask prodrug bispecific tumour microenvironment")

    c = Cv()
    for i in range(5):
        u = Cv(); igg(u, Larm=FAB, Rarm=FAB, hinge=8, ticks=0, ang=30)
        a = 30 + i * 60
        x, y = off((0, 0), a, 27); c.place(u, x, y, a, .42)
        c.line((0, 0), off((0, 0), a, 13), 1.6)
    x, y = off((0, 0), 330, 17); c.line((0, 0), (x, y)); scfv(c, Fr(x, y, 330), A)
    c.circ(0, 0, 7, fill=F2)
    fin(c, "ab_igm_tce", "IgM T-cell engager", "bispecific IgM decavalent anti-CD3 scFv on J chain avidity")

    # ------------------------------------------------------------ CAR designs and synthetic receptors
    scf = lambda col: (lambda c, fr: scfv(c, fr, col))

    def chain(c, x, binder, doms, cyt_y=19):
        """doms: (colour, opacity, mark, height) below the membrane."""
        tm(c, x); c.wavy((x, -3), (x, -13), amp=1.3, waves=1.5); binder(c, Fr(x, -13.5))
        y = cyt_y; fr = Fr(x, y, 180); u = 0
        c.line((x, 18), (x, y + 1))
        for col, op, mark, h in doms:
            c.dom(fr, u + h / 2, 0, col, op, mark, w=11, h=h, rx=3.4); u += h + 2.2
            c.line(fr.pt(u - 3), fr.pt(u + 1))
        return y + u

    c = Cv(); chain(c, 0, scf(F), [(F2, 1, None, 11), (F2, LOP, None, 11)]); chain(c, 40, scf(A), [(D, 1, "itam", 20)]); memb(c, -21, 40 + K + 21, 0)
    fin(c, "ab_car_split_and", "Split-signal CAR (AND gate)", "logic gated CAR AND gate signal 1 and costimulation on separate receptors dual antigen")
    c = Cv(); chain(c, 0, scf(F), [(F2, 1, None, 11), (D, 1, "itam", 20)]); chain(c, 40, scf(A), [(A, 1, "minus", 14), (A, LOP, "minus", 14)]); memb(c, -21, 40 + K + 21, 0)
    fin(c, "ab_icar_not_gate", "Inhibitory CAR (NOT gate)", "iCAR logic gate PD-1 CTLA-4 inhibitory domain protect healthy tissue")
    c = Cv(); chain(c, 0, lambda c, fr: scfv(c, fr, F2), [(F2, 1, None, 11), (D, 1, "itam", 20)])
    yt = -13.5 - H
    c.line((K / 2, yt - 1), (K / 2, yt - 8)); c.circ(K / 2, yt - 11, 4.4, fill=A)
    a = arm(c, Fr(K / 2 - 2, yt - 17, -20, 1), fablv(F))
    memb(c, -21, K + 21, 0)
    fin(c, "ab_car_adapter", "Switchable (adapter) CAR", "universal CAR adaptor tag anti-tag antibody switch tunable")
    c = Cv(); tm(c, 0); c.wavy((0, -3), (0, -9), amp=1.0, waves=1)
    c.rect(-6, -23, 12, 15, rx=3, fill=A); scfv(c, Fr(0, -24.5), F)
    c.line((0, 18), (0, 24)); c.shape([(-8, 26), (6, 24), (10, 34), (0, 40), (-9, 36)], fill=F2)
    c.curve([(11, 36), (22, 40), (24, 48)], LW); arrowhead(c, (24.5, 51), 172, 3.4)
    c.curve([(6, 58), (14, 52), (22, 60), (30, 54), (38, 60), (44, 56)], 2.4, "mid", D)
    memb(c, -24, 46, 0)
    fin(c, "ab_synnotch", "synNotch receptor", "synthetic Notch receptor released transcription factor logic gate engineered T cell")
    c = Cv(); tm(c, 0); c.dom(Fr(0, -5), H / 2, 0, A, 1)
    c.line((0, 18), (0, 21)); c.dom(Fr(0, 21, 180), 9, 0, F2, 1, None, w=11, h=18, rx=3.4)
    memb(c, -19, 19, 0)
    fin(c, "ab_switch_receptor", "Chimeric switch receptor", "PD-1 CD28 switch receptor armoured cell therapy converts inhibitory signal")
    c = Cv(); tm(c, 0); c.wavy((0, -3), (0, -10), amp=1.0, waves=1)
    for x in (-7, 7):
        c.line((0, -10), (x, -15)); cyto(c, x * 1.5, -22, 8, F2 if x < 0 else A, seed=4 + x)
    memb(c, -22, 22, 0)
    fin(c, "ab_membrane_cytokine", "Membrane-bound cytokine", "tethered IL-15 membrane anchored cytokine armoured CAR-NK")

    # ------------------------------------------------------------ conjugate chemistry
    c = Cv()
    c.circ(0, 0, 9, fill=D)
    c.line((8, 0), (18, -5)); c.line((18, -5), (28, 2)); c.line((28, 2), (38, -3))
    c.rect(38, -10, 16, 14, rx=4, fill=F2)
    c.line((54, -3), (62, -3)); star(c, 72, -3, 12, A, 8)
    c.line((-9, 0), (-17, 0)); c.rect(-30, -7, 13, 14, rx=3, fill=F)
    fin(c, "ab_linker_payload", "Linker–payload", "ADC linker payload cleavable valine citrulline maleimide drug-linker warhead")

    def post_dac(c, r):
        for sd, a in (("l", -95), ("r", 95)):
            x, y = ch2pt(r, sd, 0, 1); q = off((x, y), a, 7); c.line((x, y), q)
            p1 = off(q, a, 4); c.circ(p1[0], p1[1], 4.2, fill=A)
            p2 = off(p1, a, 10); c.line(off(p1, a, 4), off(p2, a, -4)); c.rect(p2[0] - 4, p2[1] - 4, 8, 8, rx=2, fill=F2)
    simple("ab_degrader_conjugate", "Degrader-antibody conjugate", "DAC antibody PROTAC conjugate targeted protein degradation payload", post=post_dac, hinge=11)

    def post_cleave(c, r):
        payload(c, ch2pt(r, "l", 0, 1), -90, 5)
        x, y = ch2pt(r, "r", 0, 1)
        c.line((x, y), (x + 5, y + 1.5)); c.line((x + 10, y + 4), (x + 15, y + 6))
        star(c, x + 21, y + 9, 5.4, F2)
        c.raw(path("M%s l4,-7 M%s l4,-7" % (P(x + 5, y - 2), P(x + 8, y + 1)), fill=N, stroke=A, sw=1.8), [(x + 5, y - 9), (x + 12, y + 1)], "front")
    simple("ab_adc_release", "ADC payload release", "linker cleavage payload release bystander effect lysosome antibody drug conjugate", post=post_cleave, hinge=11)
