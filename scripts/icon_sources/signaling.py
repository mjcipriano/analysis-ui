"""Signalling & immunology icons -> backend/analysis_ui/icons/signaling.json

Original drawings. Run:  python scripts/icon_sources/signaling.py
"""
import sys; sys.dont_write_bytecode = True
from lib import *
L=Lib("Signalling & immunology",36,"signaling.json"); add=L.add
MEM="#F2B5A4"; ORANGE="#F2A65A"; DV="#5B5BA8"; LORANGE="#FBD9A8"
# ------------------------------------------------------------------ helpers (local to this script)
def memb(x0,x1,yt,yb,r=3.6,col=F2):
    """Lipid bilayer band: two rows of head groups with tails."""
    k=max(2,int((x1-x0)/(2*r+0.5))); s=""
    for i in range(k):
        x=x0+r+(x1-x0-2*r)*i/(k-1)
        s+=line(x,yt,x,yt+(yb-yt)*.42,O,1.3)+line(x,yb,x,yb-(yb-yt)*.42,O,1.3)
    for i in range(k):
        x=x0+r+(x1-x0-2*r)*i/(k-1)
        s+=circ(x,yt,r,fill=col,sw=1.4)+circ(x,yb,r,fill=col,sw=1.4)
    return s
def vmemb(xl,y0,y1,w=16,r=3.6,col=F2):
    """The same bilayer running vertically; xl = x of the left row of heads."""
    return g(memb(y0,y1,0,w,r,col),"translate(%s 0) rotate(90)"%n(xl+w))
def head(x,y,deg,hs=4.5,col=O,**kw):
    return poly([(x,y),pol(x,y,hs*1.9,deg+180-27),pol(x,y,hs*1.9,deg+180+27)],fill=col,stroke=col,sw=1.2,**kw)
def arrow(x1,y1,x2,y2,col=O,sw=2.5,hs=4.5,**kw):
    a=math.atan2(y2-y1,x2-x1); deg=math.degrees(a)
    return line(x1,y1,x2-math.cos(a)*hs*1.2,y2-math.sin(a)*hs*1.2,col,sw,**kw)+head(x2,y2,deg,hs,col,**kw)
def carrow(d,x,y,deg,col=O,sw=2.5,hs=4.5,**kw):
    """A curved shaft (path d) with an arrowhead whose tip is at x,y pointing along deg."""
    return stroke(d,col,sw,**kw)+head(x,y,deg,hs,col)
def tbar(x1,y1,x2,y2,col=O,sw=2.5,w=6):
    a=math.atan2(y2-y1,x2-x1); px,py=-math.sin(a)*w,math.cos(a)*w
    return line(x1,y1,x2,y2,col,sw)+line(x2-px,y2-py,x2+px,y2+py,col,sw)
def rod(x,y0,y1,w=7,fill=F,sw=2.2,**kw): return rect(x-w/2.0,y0,w,y1-y0,rx=w/2.0,fill=fill,sw=sw,**kw)
def dom(x,y,rx,ry,deg=0,fill=F,sw=2.2,**kw):
    s=ell(x,y,rx,ry,fill=fill,sw=sw,**kw)
    return rot(s,deg,x,y) if deg else s
def phos(x,y,r=3.6,col=O): return circ(x,y,r,fill=col,stroke=O,sw=1.5)
def plus(x,y,s=4,col=O,sw=2.2): return line(x-s,y,x+s,y,col,sw)+line(x,y-s,x,y+s,col,sw)
def minus(x,y,s=4,col=O,sw=2.2): return line(x-s,y,x+s,y,col,sw)
def dna(x0,x1,y,amp=6,periods=3,c1=F,c2=A,w=3.2,rungs=True):
    d1=wave(x0,y,x1,amp,periods); d2=wave(x0,y,x1,-amp,periods); s=""
    if rungs:
        k=int(periods*4)
        for i in range(k):
            x=x0+(x1-x0)*(i+.5)/k; h=amp*abs(math.sin(2*math.pi*(i+.5)/4))
            if h>amp*.5: s+=line(x,y-h+1,x,y+h-1,O,1.3,stroke_opacity=.55)
    return s+stroke(d2,O,w+2.6)+stroke(d2,c2,w)+stroke(d1,O,w+2.6)+stroke(d1,c1,w)
def band(ds,w=7,fill=F2,sw=2.2,**kw):
    o,f=tubes(ds,w,fill=fill,sw=sw,**kw); return o+f
def pacman(cx,cy,r,deg=0,mouth=38,fill=F,sw=2.4):
    a,b=pol(cx,cy,r,mouth),pol(cx,cy,r,-mouth)
    s=path("M%s L%s A%s %s 0 1 1 %s Z"%(P(cx-r*.15,cy),P(*a),n(r),n(r),P(*b)),fill=fill,sw=sw)
    return rot(s,deg,cx,cy) if deg else s
def hexa(x,y,r,fill=A,sw=2,start=0,**kw): return poly(regpts(x,y,r,6,start),fill=fill,sw=sw,**kw)
def zig(x,y,dx,dy,k,amp,col=O,sw=2,**kw):
    """zig-zag (fatty acyl tail) from x,y in k segments"""
    L_=math.hypot(dx,dy); ux,uy=dx/L_,dy/L_; pts=[(x,y)]
    for i in range(1,k+1):
        s=amp if i%2 else -amp
        if i==k: s=0
        pts.append((x+dx*i/k-uy*s,y+dy*i/k+ux*s))
    return pline(pts,col,sw,**kw)

# ================================================================== immune receptors
add("sig_mhc1","MHC class I with peptide","HLA-A HLA-B antigen presentation beta-2 microglobulin CD8 epitope pMHC",
    memb(6,94,74,94)+rod(50,60,106,w=8)+dom(50,58,10,12)+circ(71,60,9.5,fill=D,sw=2.2)
    +rect(22,26,56,22,rx=10,sw=2.2)+dom(31,24,10,7)+dom(69,24,10,7)+rect(39,15,22,9,rx=4.5,fill=A,sw=2),
    vb=(100,112),fill=BLUE,accent=CORAL,detail=TEAL,fill2=MEM)
add("sig_mhc2","MHC class II with peptide","HLA-DR antigen presentation CD4 helper epitope pMHC APC",
    memb(6,94,74,94)+rod(40,62,106)+rod(60,62,106,fill=D)+dom(39,58,9.5,12)+dom(61,58,9.5,12,fill=D)
    +dom(36,33,13,13.5)+dom(64,33,13,13.5,fill=D)+rect(28,13,44,9,rx=4.5,fill=A,sw=2),
    vb=(100,112),fill=BLUE,accent=CORAL,detail=TEAL,fill2=MEM)
s=memb(5,115,64,84)
for x in (22,34,86,98): s+=rod(x,56,112,w=5,fill=D,sw=2)+dom(x,50,6.5,10,fill=D,sw=2)+circ(x,104,3.4,fill=A,sw=1.5)
s+=rod(53,54,100,w=7)+rod(67,54,100,w=7,fill=A)+dom(52,47,8.5,11.5)+dom(68,47,8.5,11.5,fill=A)+dom(50,23,9.5,12.5,-8)+dom(70,23,9.5,12.5,8,fill=A)
add("sig_tcr_cd3","TCR–CD3 complex","T cell receptor alpha beta CD3 epsilon gamma delta zeta ITAM signalling",s,vb=(120,118),fill=BLUE,accent=CORAL,detail=TEAL,fill2=MEM)
add("sig_cd4","CD4 co-receptor","helper T cell coreceptor Lck four Ig domains MHC class II",
    g(memb(5,85,80,100)+rod(45,70,114,w=6.5)+dom(45,65,8,10)+dom(42,47,8,10,-8)+dom(46,29,8,10,8)+dom(43,12,8.5,9.5,-8)+dom(56,115,10,6.5,fill=A),"translate(0 2)"),
    vb=(90,128),fill=TEAL,accent=YELLOW,fill2=MEM)
add("sig_cd8","CD8 co-receptor","cytotoxic T cell coreceptor Lck alpha beta dimer MHC class I",
    memb(5,85,80,100)+rod(39,28,114,w=5)+rod(51,28,114,w=5,fill=D)+dom(34,19,10.5,13.5,-12)+dom(56,19,10.5,13.5,12,fill=D)+dom(29,115,10,6.5,fill=A),
    vb=(90,126),fill=TEAL,accent=YELLOW,detail=GREEN,fill2=MEM)
def two_cells(top,bottom,badge):
    return memb(6,94,8,26)+memb(6,94,104,122)+top+bottom+badge
badge_plus=circ(80,65,10,fill=D,sw=2.2)+plus(80,65,5,O,2.6)
badge_minus=circ(80,65,10,fill=D,sw=2.2)+minus(80,65,5,O,2.6)
add("sig_cd28_b7","CD28–B7 costimulation","CD80 CD86 costimulatory signal 2 T cell activation APC",
    two_cells(rod(50,16,38,w=6,fill=A)+dom(50,42,9,9,fill=A)+dom(50,59,10.5,10,fill=A),
              rod(43,90,114,w=5.5)+rod(57,90,114,w=5.5)+dom(41,82,8.5,12.5,-14)+dom(59,82,8.5,12.5,14),badge_plus),
    vb=(100,130),fill=BLUE,accent=ORANGE,detail=GREEN,fill2=MEM)
add("sig_pd1_pdl1","PD-1 / PD-L1 checkpoint","programmed death checkpoint inhibitor immunotherapy exhaustion CD274 PDCD1",
    two_cells(rod(46,16,36,w=6,fill=A)+dom(46,40,9.5,9,fill=A)+dom(48,57,11,10,8,fill=A),
              rod(52,88,114,w=6)+dom(52,80,10.5,13,6),badge_minus),
    vb=(100,130),fill=VIOLET,accent=CORAL,detail=YELLOW,fill2=MEM)
b7=lambda x,sg: rot(rod(x,4,22,w=5.5,fill=A,sw=2)+dom(x,30,8,10,fill=A),sg*24,x,40)
add("sig_ctla4","CTLA-4 dimer with B7","CD152 checkpoint inhibitory receptor CD80 CD86 ipilimumab Treg",
    memb(6,94,80,100)+rod(42,66,112,w=6)+rod(58,66,112,w=6)+line(45,72,55,72,O,2)+dom(39,58,9.5,13,-16)+dom(61,58,9.5,13,16)
    +b7(28,-1)+b7(72,1),vb=(100,118),fill=VIOLET,accent=ORANGE,fill2=MEM)
add("sig_jak_stat","Cytokine receptor with JAK–STAT","interleukin interferon receptor dimer Janus kinase STAT phosphorylation signalling",
    memb(5,105,46,64)+rod(45,36,88)+rod(65,36,88)+dom(41,29,9,13,-14)+dom(69,29,9,13,14)+circ(55,13,9.5,fill=A,sw=2.2)
    +dom(32,80,11,8.5,fill=D)+dom(78,80,11,8.5,fill=D)+phos(45,90,3)+phos(65,90,3)
    +arrow(55,94,55,104,hs=3.6)+dom(47,117,11,8,-25,fill=A)+dom(63,117,11,8,25,fill=A)+phos(55,112,3),
    vb=(110,130),fill=BLUE,accent=CORAL,detail=TEAL,fill2=MEM)
add("sig_tlr","Toll-like receptor dimer","TLR4 TLR3 pattern recognition PRR innate immunity LPS TIR MyD88 horseshoe",
    memb(5,105,64,84)+band(["M19,48 A15.5,15.5 0 0 1 50,44 V100","M91,48 A15.5,15.5 0 0 0 60,44 V100"],8.5,fill=F)
    +circ(44,107,9.5,fill=D,sw=2.2)+circ(66,107,9.5,fill=D,sw=2.2)+hexa(55,17,7.5,fill=A),
    vb=(110,120),fill=TEAL,accent=CORAL,detail=VIOLET,fill2=MEM)
add("sig_inflammasome","Inflammasome","NLRP3 NOD-like receptor NLR ASC caspase-1 pyroptosis IL-1beta wheel",
    ring(10,poly([pol(50,50,15,-90-10),pol(50,50,45,-90-14.5),pol(50,50,45,-90+14.5),pol(50,50,15,-90+10)],sw=2.2)+circ(50,13,3,fill=O,stroke=None,fill_opacity=.3))
    +circ(50,50,18,fill=A,sw=2.4)+ring(5,circ(50,39.5,4.2,fill=D,sw=1.6))+circ(50,50,4.5,fill=D,sw=1.6),
    fill=VIOLET,accent=YELLOW,detail=CORAL)
add("sig_cgas_sting","cGAS–STING pathway","cytosolic DNA sensing cGAMP interferon innate immunity ER",
    dna(8,102,15,6,3,c1=F2,c2=F2)+dom(55,16,17,12)+arrow(55,31,55,41,hs=3.6)+circ(55,51,5,fill=N,stroke=O,sw=6.5)+circ(55,51,5,fill=N,stroke=A,sw=3)
    +memb(5,105,88,106)+rod(48,78,112,w=6,fill=D)+rod(62,78,112,w=6,fill=D)+dom(43,70,8,13.5,-20,fill=D)+dom(67,70,8,13.5,20,fill=D),
    vb=(110,116),fill=TEAL,accent=CORAL,detail=VIOLET,fill2=MEM)
add("sig_c3_convertase","C3 convertase","complement C3bBb alternative pathway opsonisation C3a C3b cleavage",
    memb(5,105,78,96)+line(44,66,44,76,O,2.5)+blob(46,46,23,k=9,jit=.1,seed=4)+blob(73,30,14,k=8,jit=.1,seed=2,fill=A)
    +circ(17,17,7,fill=D,sw=2)+stroke("M27,25 l4,4 M21,29 l2,5 M30,19 l5,1",O,1.8),
    vb=(110,102),fill=TEAL,accent=CORAL,detail=YELLOW,fill2=MEM)
s=memb(5,33,48,72)+memb(77,105,48,72)
s+="".join(rect(34+8.4*i,27,8.4,62,rx=4,sw=2) for i in range(5))+ell(55,27,21,6.5,sw=2)+ell(55,27,15.5,3.8,fill=O,stroke=None,fill_opacity=.45)
s+=blob(24,34,10.5,k=8,jit=.1,seed=3,fill=D,sw=2.2)+dots([(55,9),(55,100),(45,104),(66,103)],4,fill=A,stroke=O,sw=1.5)
add("sig_mac_pore","Membrane attack complex","MAC complement C5b-9 pore lysis terminal pathway perforin",s,vb=(110,112),fill=TEAL,accent=YELLOW,detail=CORAL,fill2=MEM)
ab=rot(rect(45.5,6,9,34,rx=4.5,fill=A,sw=2.2),-36,50,40)+rot(rect(45.5,6,9,34,rx=4.5,fill=A,sw=2.2),36,50,40)+rect(45.5,33,9,32,rx=4.5,fill=A,sw=2.2)
add("sig_fc_receptor","Fc receptor with antibody","FcγR CD16 CD32 CD64 FcRn ADCC phagocytosis IgG ITAM",
    memb(6,94,86,104)+rod(50,78,116,w=7)+ab+dom(39,70,8,13,-38)+dom(61,70,8,13,38),
    vb=(100,122),fill=TEAL,accent=BLUE,fill2=MEM)
add("sig_integrin_bent","Integrin (bent, inactive)","integrin alpha beta closed low affinity inside-out adhesion",
    memb(6,94,72,92)+band(["M58,103 V38 Q58,17 40,17 Q24,17 22,32"],6.5,fill=A)+band(["M44,103 V50 Q44,37 37,37"],6.5,fill=F)
    +dom(21,43,9.5,12,fill=A)+dom(37,47,8.5,11),vb=(100,112),fill=TEAL,accent=VIOLET,fill2=MEM)
add("sig_integrin_extended","Integrin (extended, active)","integrin alpha beta open high affinity ligand ECM adhesion talin",
    memb(6,94,86,106)+band(["M44,118 V34"],6.5,fill=F)+band(["M56,118 V34"],6.5,fill=A)+dom(39,25,11,13.5,-16)+dom(61,25,11,13.5,16,fill=A)
    +rect(24,3,52,9,rx=4.5,fill=D,sw=2.2),vb=(100,128),fill=TEAL,accent=VIOLET,detail=YELLOW,fill2=MEM)
s=vmemb(6,6,94)+vmemb(118,6,94)
for y in (17,45,73):
    s+="".join(dom(31+12.5*i,y,6.8,5) for i in range(5))+"".join(dom(109-12.5*i,y+10,6.8,5,fill=A) for i in range(5))
    s+=dots([(37.2+12.5*i,y+5) for i in range(4)],1.7,fill=D)+dots([(102.8-12.5*i,y+5) for i in range(4)],1.7,fill=D)
add("sig_cadherin_junction","Cadherin junction","adherens junction E-cadherin cell adhesion calcium homophilic",s,vb=(140,100),fill=BLUE,accent=CORAL,detail=SLATE,fill2=MEM)
add("sig_selectin","Selectin","E-selectin P-selectin L-selectin lectin rolling adhesion sialyl Lewis X",
    memb(5,85,92,110)+rod(45,84,120,w=5.5)+"".join(circ(45,y,5.8,sw=2) for y in (84,73,62,51))+circ(45,39.5,6.3,fill=D,sw=2)
    +path("M30,24 Q30,10 45,10 Q60,10 60,21 L52,24 L60,29 Q58,35 45,35 Q30,35 30,24Z",fill=A,sw=2.2)+hexa(66,24,7,fill=D),
    vb=(90,124),fill=TEAL,accent=CORAL,detail=YELLOW,fill2=MEM)
s=memb(5,105,50,78)+"".join(rect(19+12*i-4.4,40,8.8,48,rx=4.4,sw=2) for i in range(7))
s+=blob(55,26,13,k=8,jit=.1,seed=5,fill=A,sw=2.2)+dots([(20,20),(90,14),(94,31),(30,7)],4.4,fill=A,stroke=O,sw=1.5)+dom(48,103,14,9,fill=D)+circ(69,104,7.5,fill=D,sw=2.2)
add("sig_chemokine_receptor","Chemokine receptor with chemokine","CXCR4 CCR5 CCR7 GPCR chemotaxis gradient CXCL12",s,vb=(110,116),fill=TEAL,accent=CORAL,detail=VIOLET,fill2=MEM)
# ================================================================== pathways
add("sig_mapk_cascade","RAS–RAF–MEK–ERK cascade","MAPK growth factor receptor RTK EGFR kinase cascade proliferation",
    memb(5,105,26,44)+rod(41,18,56,w=6)+rod(55,18,56,w=6)+dom(38,13,7.5,9.5,-10)+dom(58,13,7.5,9.5,10)
    +circ(78,55,8.5,fill=A,sw=2.2)+arrow(75,66,72,74,hs=3.4)+dom(67,84,12,8.5,fill=D)+arrow(62,95,59,102,hs=3.4)+dom(54,112,12,8.5,fill=D)
    +arrow(49,123,46,130,hs=3.4)+dom(41,140,12,8.5,fill=D)+phos(54,134,3.6,A),
    vb=(110,152),fill=BLUE,accent=CORAL,detail=TEAL,fill2=MEM)
s=memb(5,115,12,30)+line(58,33,58,38,O,2)+hexa(58,43,6.5,fill=D)+dots([(50,48),(66,48),(58,52)],2.4,fill=O)
s+=dom(27,45,15,10)+circ(41,52,7.5,sw=2.2)+dom(75,56,13,10.5,fill=D)+arrow(75,70,75,82,hs=3.8)+dom(68,100,24,14,fill=A)+circ(92,92,10,fill=A,sw=2.2)
add("sig_pi3k_akt_mtor","PI3K–AKT–mTOR pathway","PIP3 phosphoinositide PKB mTORC1 growth survival metabolism PTEN",s,vb=(120,118),fill=BLUE,accent=CORAL,detail=TEAL,fill2=MEM)
s=memb(5,105,54,78)+"".join(rect(30+10*i-4,46,8,42,rx=4,sw=2) for i in range(4))+line(45,40,45,47,O,2.5)+dom(45,32,13,9.5)
s+=rod(86,44,96,w=6,fill=D)+"".join(circ(86,y,6.5,fill=D,sw=2) for y in (41,29,17))+dom(65,17,14,9,-8,fill=A)+dom(48,103,16,9,fill=A,fill_opacity=.55)
add("sig_wnt_frizzled","Wnt–Frizzled–LRP receptor","Wnt ligand Frizzled LRP5 LRP6 Dishevelled canonical signalling",s,vb=(110,116),fill=TEAL,accent=CORAL,detail=VIOLET,fill2=MEM)
add("sig_destruction_complex","β-catenin destruction complex","Wnt Axin APC GSK3 CK1 beta-catenin phosphorylation degradation",
    dom(40,32,26,17,fill=F2)+rect(12,50,96,15,rx=7.5)+circ(76,40,11.5,fill=D,sw=2.2)+circ(98,44,9,fill=D,sw=2.2)
    +dom(58,80,22,11,fill=A)+phos(44,69,3.4)+phos(56,68,3.4)+phos(68,69,3.4),
    vb=(120,96),fill=BLUE,accent=CORAL,detail=TEAL,fill2=YELLOW)
add("sig_notch","Notch receptor with ligand","Delta Jagged DLL4 juxtacrine NICD gamma-secretase lateral inhibition",
    memb(6,94,8,26)+memb(6,94,98,116)+rod(50,16,34,w=6,fill=A)+circ(50,37,6.5,fill=A,sw=2)+circ(50,49,7,fill=A,sw=2)
    +rod(50,88,119,w=6)+"".join(circ(50,y,6.2,sw=2) for y in (61.5,73,84.5))+dom(50,131,12,8,fill=D)+stroke("M38,121 l5,3 M62,121 l-5,3",O,2),
    vb=(100,144),fill=BLUE,accent=CORAL,detail=YELLOW,fill2=MEM)
s=memb(5,125,46,70)+"".join(rect(15+10*i-4,38,8,42,rx=4,sw=2) for i in range(6))+dom(26,29,11.5,9)+dom(54,29,11.5,9)+circ(40,16,10.5,fill=A,sw=2.2)
s+="".join(rect(94+10*i-4,38,8,42,rx=4,fill=D,sw=2) for i in range(3))+line(104,31,104,39,O,2.5)+dom(104,23,11.5,9,fill=D)
add("sig_hedgehog","Hedgehog–Patched–Smoothened","Shh PTCH1 SMO GLI morphogen signalling cilium",s,vb=(130,90),fill=TEAL,accent=CORAL,detail=VIOLET,fill2=MEM)
add("sig_tgfb_smad","TGF-β receptor with SMADs","transforming growth factor BMP activin SMAD2 SMAD3 SMAD4 serine threonine kinase",
    memb(5,105,42,60)+rod(42,30,74)+rod(68,30,74,fill=D)+circ(42,25,8.5,sw=2.2)+circ(68,25,8.5,fill=D,sw=2.2)+dom(55,12,17,6.5,fill=A)
    +dom(40,82,10.5,9)+dom(70,82,10.5,9,fill=D)+arrow(55,90,55,101,hs=3.6)
    +line(47,116,63,116,O,6.5)+line(47,116,63,116,A,2.5)+circ(43,116,8.5,fill=A,sw=2.2)+circ(67,116,8.5,fill=A,sw=2.2)+phos(77,109,3.2),
    vb=(110,130),fill=BLUE,accent=CORAL,detail=TEAL,fill2=MEM)
add("sig_nfkb","NF-κB activation (IκB release)","NFkB p65 p50 RelA IkB IKK inflammation transcription factor",
    dom(26,54,13,17)+dom(46,54,13,17,fill=A)+rot(rect(10,26,52,13,rx=6.5,fill=D,sw=2.2),-6,36,32)+arrow(68,54,84,54)
    +dom(104,58,13,17)+dom(124,58,13,17,fill=A)+rot(rect(90,14,17,10,rx=5,fill=D,sw=2,opacity=.6),-24,98,19)+rot(rect(116,10,15,10,rx=5,fill=D,sw=2,opacity=.6),20,123,15)
    +phos(111,24,3.2),vb=(144,84),fill=BLUE,accent=TEAL,detail=CORAL)
nr=lambda x,sg: rod(x,48,66,w=7)+dom(x+2*sg,72,11.5,10)+dom(x-3*sg,34,15.5,18)+hexa(x-3*sg,34,6.5,fill=A)
add("sig_nuclear_receptor","Nuclear receptor on DNA","steroid hormone receptor glucocorticoid estrogen androgen response element ligand",
    dna(6,114,82,7,3,c1=D,c2=F2)+nr(44,-1)+nr(76,1),vb=(120,100),fill=TEAL,accent=CORAL,detail=BLUE,fill2=YELLOW)
# ================================================================== second messengers & G proteins
def cyclic(extra=""):
    s=line(31,62,47,50,O,2.5)+line(30,70,48,70,O,2.5)+line(66,44,74,36,O,2.5)
    s+=poly(regpts(58,58,14.5,5,start=-90),sw=2.3)+poly(regpts(63,25,10,5,start=18),fill=D,sw=2.3)+hexa(80,22,11,fill=D,sw=2.3,start=0)
    return s+extra+circ(22,67,11,fill=A,sw=2.3)
add("sig_camp","cAMP","cyclic AMP second messenger adenylyl cyclase PKA",cyclic(),vb=(100,84),fill=YELLOW,accent=CORAL,detail=BLUE)
add("sig_cgmp","cGMP","cyclic GMP second messenger guanylyl cyclase PKG nitric oxide",
    g(cyclic(line(84,9,84,2,O,2.3)+line(88.5,10,88.5,3,O,2.3)+line(90,28,97,32,O,2.3)),"translate(-2 5)"),vb=(100,88),fill=YELLOW,accent=CORAL,detail=GREEN)
ca=lambda x,y,r: circ(x,y,r,fill=A,sw=2.4)+plus(x-r*.36,y,r*.24,O,2)+plus(x+r*.36,y,r*.24,O,2)
add("sig_calcium","Calcium ions","Ca2+ second messenger calcium signalling flux store release",
    ca(30,30,17)+ca(68,36,14)+ca(46,68,15.5)+circ(80,70,6,fill=A,sw=2)+circ(13,62,5,fill=A,sw=2)+circ(58,10,4.5,fill=A,sw=2),
    vb=(92,90),accent=SKY)
hx=regpts(50,50,19,6,start=-30)
s="".join(line(*pol(50,50,19,a),*pol(50,50,30,a),O,2.5) for a in (150,-30,30))+"".join(line(*pol(50,50,19,a),*pol(50,50,27,a),O,2.3) for a in (-90,90,-150))
s+=poly(hx,sw=2.4)+"".join(circ(*pol(50,50,36,a),9.5,fill=A,sw=2.3) for a in (150,-30,30))
add("sig_ip3","IP3","inositol trisphosphate second messenger calcium release PLC",s,fill=LBLUE,accent=CORAL)
s=line(22,20,22,60,O,2.5)+zig(22,20,74,0,9,5,O,7)+zig(22,20,74,0,9,5,F,3.2)+zig(22,40,74,0,9,5,O,7)+zig(22,40,74,0,9,5,F,3.2)
s+=line(22,60,36,60,O,2.5)+circ(42,60,7,fill=A,sw=2.2)+dots([(22,20),(22,40),(22,60)],4.2,fill=D,stroke=O,sw=1.8)
add("sig_dag","Diacylglycerol (DAG)","second messenger lipid PKC PLC glycerol",g(s,"translate(-7 -2)"),vb=(102,76),fill=YELLOW,accent=CORAL,detail=BLUE)
s=zig(36,36,-2,-30,5,3.5,O,2.2)+zig(92,30,2,-24,4,3.5,O,2.2)
s+=blob(40,62,24,k=9,jit=.09,seed=7)+hexa(36,60,8,fill=A)+circ(48,60,3.6,fill=A,sw=1.6)
s+=rot(rect(86,26,9,48,rx=4.5,fill=F2,sw=2.2),14,90,50)+circ(74,62,17,fill=D,sw=2.4)+ring(7,line(74,50,74,56,O,1.6,stroke_opacity=.5),74,62)+circ(74,62,3.6,fill=O,stroke=None,fill_opacity=.5)
add("sig_g_protein","Heterotrimeric G protein","G alpha beta gamma GDP GTP GPCR Gs Gi Gq transducer",s,vb=(110,92),fill=TEAL,accent=CORAL,detail=VIOLET,fill2=YELLOW)
def union(sh,fill=F,sw=2.4):
    """Several overlapping shapes drawn as one outlined body. Shapes: ("c",cx,cy,r) ("e",cx,cy,rx,ry[,deg]) ("r",x,y,w,h,rx[,deg])."""
    def mk(t,f,st,w):
        if t[0]=="c": return circ(t[1],t[2],t[3],fill=f,stroke=st,sw=w)
        if t[0]=="e":
            q=ell(t[1],t[2],t[3],t[4],fill=f,stroke=st,sw=w); return rot(q,t[5],t[1],t[2]) if len(t)>5 and t[5] else q
        q=rect(t[1],t[2],t[3],t[4],rx=t[5],fill=f,stroke=st,sw=w); return rot(q,t[6],t[1]+t[3]/2.0,t[2]+t[4]/2.0) if len(t)>6 and t[6] else q
    return "".join(mk(t,O,O,2*sw) for t in sh)+"".join(mk(t,fill,None,0) for t in sh)
def drop(x,y,s,fill=A,sw=1.8):
    d="M%s C%s %s %s C%s %s %s C%s %s %s C%s %s %sZ"%(P(x,y-s*1.25),P(x+s*.35,y-s*.5),P(x+s*.9,y+s*.05),P(x+s*.9,y+s*.45),
        P(x+s*.9,y+s*.95),P(x+s*.5,y+s*1.25),P(x,y+s*1.25),P(x-s*.5,y+s*1.25),P(x-s*.9,y+s*.95),P(x-s*.9,y+s*.45),
        P(x-s*.9,y+s*.05),P(x-s*.35,y-s*.5),P(x,y-s*1.25))
    return path(d,fill=fill,sw=sw)
def strand(d,col,w=3,sw=1.6,**kw): return stroke(d,O,w+2*sw,**kw)+stroke(d,col,w,**kw)
def cell(x,y,r,fill=F,nfill=A,nr=.5,sw=2.3,dx=0,dy=0): return circ(x,y,r,fill=fill,sw=sw)+circ(x+dx,y+dy,r*nr,fill=nfill,sw=sw*.8)
# ================================================================== enzymes, channels, pumps
s=memb(5,105,30,54)+"".join(rect(x-4.2,22,8.4,40,rx=4.2,sw=2) for x in (25,35,45,65,75,85))
s+=union([("e",43,76,15,13),("e",67,76,15,13)],fill=D,sw=2.2)+dots([(16,104),(24,104),(32,104)],3.6,fill=A,stroke=O,sw=1.5)+arrow(42,104,62,104,hs=3.8)
s+=circ(78,104,5.5,fill=N,stroke=O,sw=6)+circ(78,104,5.5,fill=N,stroke=A,sw=2.8)
add("sig_adenylyl_cyclase","Adenylyl cyclase","adenylate cyclase AC ATP to cAMP Gs effector enzyme",g(s,"translate(0 -12)"),vb=(110,108),fill=TEAL,accent=CORAL,detail=VIOLET,fill2=MEM)
add("sig_plc","Phospholipase C","PLC PIP2 hydrolysis IP3 DAG Gq effector enzyme",
    memb(5,105,12,32)+line(66,35,66,42,O,2.2)+hexa(66,48,7,fill=A)+pacman(40,56,19,deg=-18)
    +arrow(73,57,82,68,hs=3.6)+hexa(89,80,7.5,fill=A)+dots([(79,86),(99,74),(93,91)],3,fill=D,stroke=O,sw=1.4),
    vb=(110,100),fill=TEAL,accent=CORAL,detail=YELLOW,fill2=MEM)
def vchan(open_):
    s=memb(5,95,38,66)
    t=0 if open_ else 9
    s+=rot(rect(26,22,17,60,rx=8,sw=2.2),-t,34.5,30)+rot(rect(57,22,17,60,rx=8,sw=2.2),t,65.5,30)
    s+=rot(rect(13,34,9,36,rx=4.5,fill=D,sw=2),-12 if open_ else 12,17.5,52)+rot(rect(78,34,9,36,rx=4.5,fill=D,sw=2),12 if open_ else -12,82.5,52)
    top,bot=(minus,plus) if open_ else (plus,minus)
    s+=top(8,22,3.4,O,2)+top(92,22,3.4,O,2)+bot(8,84,3.4,O,2)+bot(92,84,3.4,O,2)
    ions=[(50,9),(50,33),(50,57),(50,81),(42,96),(59,97)] if open_ else [(50,26),(40,13),(60,13)]
    return s+dots(ions,4.3,fill=A,stroke=O,sw=1.5)
add("sig_channel_voltage_closed","Voltage-gated channel (closed)","Nav Kv Cav resting membrane potential gate voltage sensor",vchan(False),vb=(100,104),fill=VIOLET,accent=YELLOW,detail=TEAL,fill2=MEM)
add("sig_channel_voltage_open","Voltage-gated channel (open)","Nav Kv Cav depolarisation ion flux gate voltage sensor",vchan(True),vb=(100,104),fill=VIOLET,accent=YELLOW,detail=TEAL,fill2=MEM)
add("sig_ligand_gated_channel","Ligand-gated ion channel","ionotropic receptor nAChR GABA-A NMDA AMPA Cys-loop",
    memb(5,95,58,82)+union([("e",35,31,14,21),("r",29,44,14,48,7)])+union([("e",65,31,14,21),("r",57,44,14,48,7)])
    +hexa(20,27,7,fill=A)+hexa(80,27,7,fill=A)+dots([(50,8),(50,40),(50,66),(50,102)],4.2,fill=D,stroke=O,sw=1.5),
    vb=(100,110),fill=VIOLET,accent=CORAL,detail=YELLOW,fill2=MEM)
add("sig_na_k_atpase","Na⁺/K⁺ ATPase pump","sodium potassium pump P-type ATPase active transport gradient",
    memb(5,105,44,70)+union([("r",35,30,40,54,14),("e",55,88,25,13)])+arrow(47,66,47,38,hs=4)+arrow(63,38,63,66,hs=4)
    +dots([(40,15),(53,9),(27,23)],5.2,fill=A,stroke=O,sw=1.8)+rect(79,88,10,10,rx=2.5,fill=D,sw=1.8)+rect(90,100,10,10,rx=2.5,fill=D,sw=1.8),
    vb=(110,114),fill=TEAL,accent=CORAL,detail=YELLOW,fill2=MEM)
hg="M28,22 H42 Q50,22 48,32 L45.5,47 Q44.5,52 45.5,57 L48,72 Q50,82 42,82 H28 Q21,82 21,75 V29 Q21,22 28,22Z"
add("sig_aquaporin","Aquaporin","water channel AQP osmosis hourglass pore",
    memb(5,95,40,64)+path(hg,sw=2.2)+g(path(hg,sw=2.2),"translate(100 0) scale(-1 1)")+drop(50,10,5)+drop(50,34,3.6)+drop(50,52,3)+drop(50,70,3.6)+drop(50,94,5),
    vb=(100,104),fill=TEAL,accent=SKY,fill2=MEM)
s=memb(5,105,18,40)+memb(5,105,58,80)
for x in (28,55,82): s+=rect(x-9.5,10,19,39,rx=5,sw=2.2)+rect(x-9.5,49,19,39,rx=5,sw=2.2)+rect(x-2.6,13,5.2,72,rx=2.6,fill=O,stroke=None,fill_opacity=.28)
s+=dots([(28,30),(55,49),(82,68)],3.6,fill=A,stroke=O,sw=1.4)
add("sig_gap_junction","Gap junction","connexin connexon hemichannel cell coupling intercellular channel",s,vb=(110,98),fill=BLUE,accent=YELLOW,fill2=MEM)
tw=lambda x: g(dna(58,92,0,3.2,1.5,c1=D,c2=A,w=2.6,rungs=False),"translate(%s 0) rotate(90)"%n(x))
add("sig_snare_fusion","Synaptic vesicle fusion (SNARE)","SNARE complex synaptobrevin syntaxin SNAP-25 exocytosis neurotransmitter release synaptotagmin",
    memb(5,105,90,108)+tw(41)+tw(69)+circ(55,34,27,sw=2.5)+dots(scatter(55,34,19,8,seed=5,mind=9),3.6,fill=A,stroke=O,sw=1.4),
    vb=(110,114),fill=LBLUE,accent=CORAL,detail=VIOLET,fill2=MEM)
ap=smooth([(15,62),(36,62),(43,56),(52,14),(61,60),(68,72),(80,65),(108,62)],closed=False,t=.8)
add("sig_action_potential","Action potential","spike membrane potential depolarisation neuron electrophysiology trace",
    line(15,50,108,50,O,1.6,stroke_dasharray="4 4",stroke_opacity=.6)+stroke(ap,O,6.4)+stroke(ap,A,3.2)+pline([(12,8),(12,80),(110,80)],O,2.6),
    vb=(120,88),accent=CORAL)
add("sig_nt_receptor","Neurotransmitter receptor","metabotropic glutamate GABA-B dopamine serotonin receptor Venus flytrap postsynaptic",
    memb(5,105,66,90)+"".join(rect(x-4.4,58,8.8,42,rx=4.4,sw=2) for x in (43,55,67))+line(55,50,55,59,O,2.5)
    +dom(45,34,10,17,-24)+dom(65,34,10,17,24)+circ(55,29,5.5,fill=A,sw=1.8)+dots([(18,24),(90,16),(28,8),(86,42),(12,46)],4.5,fill=A,stroke=O,sw=1.5),
    vb=(110,106),fill=BLUE,accent=CORAL,fill2=MEM)
# ================================================================== cell death
add("sig_apoptosome","Apoptosome","APAF-1 cytochrome c caspase-9 intrinsic apoptosis wheel heptamer",
    ring(7,rod(50,13,42,w=6.5,sw=2)+dom(50,12,9.5,7.5)+circ(50,29,4.4,fill=D,sw=1.6))+circ(50,50,14,fill=A,sw=2.4)+circ(50,50,5,fill=O,stroke=None,fill_opacity=.35),
    fill=TEAL,accent=YELLOW,detail=CORAL)
fr=lambda x,y,a: rot(rect(x-6,y-3,12,6,rx=3,fill=D,sw=1.8),a,x,y)
add("sig_caspase_cascade","Caspase cascade","initiator executioner caspase-8 caspase-9 caspase-3 apoptosis proteolysis cleavage",
    pacman(55,22,18,deg=90)+arrow(43,42,35,52,hs=3.8)+arrow(67,42,75,52,hs=3.8)+pacman(29,70,14,deg=90,fill=A)+pacman(81,70,14,deg=90,fill=A)
    +fr(19,100,-20)+fr(34,106,15)+fr(45,96,-35)+fr(70,104,25)+fr(84,98,-12)+fr(97,107,30),
    vb=(110,116),fill=VIOLET,accent=CORAL,detail=YELLOW)
s=rect(8,36,114,56,rx=28)+rect(16,44,98,40,rx=20,fill=F2,sw=2)
for x in (34,58,82): s+=rect(x-3.5,41,7,26,rx=3.5,sw=2)+rect(x-2.4,40,4.8,6,stroke=None)
for x in (46,70,94): s+=rect(x-3.5,61,7,26,rx=3.5,sw=2)+rect(x-2.4,82,4.8,6,stroke=None)
s+=rect(59,33.5,14,12.5,fill=F2,stroke=None)+dom(57,40,5.5,9.5,fill=A,sw=2)+dom(75,40,5.5,9.5,fill=A,sw=2)
s+=dots([(66,50),(66,36),(62,22),(72,12),(84,22),(54,10)],3.8,fill=D,stroke=O,sw=1.5)
add("sig_bax_pore","BAX/BAK pore on mitochondrion","BCL-2 family MOMP cytochrome c release intrinsic apoptosis outer membrane permeabilisation",s,vb=(130,98),fill=ORANGE,accent=VIOLET,detail=RED,fill2=LORANGE)
add("sig_death_receptor","Death receptor trimer","Fas TNFR1 TRAIL DR5 FasL death domain DISC extrinsic apoptosis",
    g(memb(6,94,58,78)+"".join(rod(x,34,92,w=6.5) for x in (36,50,64))+"".join(dom(x,38,6.5,10) for x in (35,50,65))
    +union([("c",38,20,10.5),("c",62,20,10.5),("c",50,12,10.5)],fill=A,sw=2.2)+"".join(circ(x,98,7.8,fill=D,sw=2.2) for x in (33,50,67)),"translate(0 4)"),
    vb=(100,114),fill=VIOLET,accent=CORAL,detail=YELLOW,fill2=MEM)
add("sig_necroptosis","Necroptosis (MLKL pore)","RIPK1 RIPK3 phospho-MLKL membrane rupture lytic cell death",
    memb(5,38,46,70)+memb(72,105,46,70)+rot(rod(46,36,82,w=7.5,fill=A),-14,46,59)+rod(55,36,82,w=7.5,fill=A)+rot(rod(64,36,82,w=7.5,fill=A),14,64,59)
    +phos(38,88,3.6,D)+phos(55,88,3.6,D)+phos(72,88,3.6,D)+dots([(55,22),(40,24),(70,24),(30,10),(55,8),(80,10)],3.6,fill=F,stroke=O,sw=1.4)
    +stroke("M43,16 l-3,-5 M67,16 l3,-5 M55,32 v-3",O,1.8),
    vb=(110,98),fill=SKY,accent=CORAL,detail=YELLOW,fill2=MEM)
# ================================================================== trafficking & proteostasis
s=blob(20,48,13,k=8,jit=.12,seed=3)+dots([(31,33),(40,25),(50,19),(61,15)],5.6,fill=A,stroke=O,sw=1.8)+arrow(38,48,52,48,hs=4)
s+=rect(58,29,11,38,rx=5.5,fill=D,sw=2.2)+rect(111,29,11,38,rx=5.5,fill=D,sw=2.2)+"".join(rect(68+11*i,22,11,52,rx=4,fill=F2,sw=2.2) for i in range(4))
s+=rot(rect(129,26,12,6,rx=3,sw=1.8),-25,135,29)+rot(rect(134,45,12,6,rx=3,sw=1.8),10,140,48)+rot(rect(128,63,12,6,rx=3,sw=1.8),30,134,66)
add("sig_ubiquitin_proteasome","Ubiquitin–proteasome degradation","UPS polyubiquitin 26S proteasome protein degradation E3 ligase PROTAC",s,vb=(152,90),fill=TEAL,accent=CORAL,detail=VIOLET,fill2=LILAC)
cargo=lambda x,y: rot(rect(x-7,y-5,14,10,rx=5,fill=D,sw=1.8),-20,x,y)
s=band([arc(26,38,17,45,315)],6.5,fill=F)+cargo(25,38)+arrow(49,38,59,38,hs=4)
s+=circ(86,38,21.5)+circ(86,38,14.5,fill=F2,sw=2)+cargo(86,38)+arrow(113,38,123,38,hs=4)
s+=union([("c",147,42,20),("c",163,19,9.5)],fill=A)+dots([(141,38),(152,48),(146,52),(155,36),(138,48)],2.8,fill=D,stroke=O,sw=1.2)
add("sig_autophagy_flux","Autophagy flux","phagophore autophagosome autolysosome lysosome fusion LC3 macroautophagy degradation",s,vb=(176,76),fill="#9AD0C2",accent=CORAL,detail=ORANGE,fill2=CREAM)
pit="M9,28 H34 Q43,28 43,38 V60 A12,12 0 0 0 67,60 V38 Q67,28 76,28 H101"
coat=[pol(55,60,19.5,a) for a in range(0,181,30)]+[(35.5,48),(74.5,48)]
add("sig_endocytosis","Endocytosis (clathrin-coated pit)","clathrin mediated endocytosis receptor internalisation coated vesicle dynamin uptake",
    dots(coat,4,fill=A,stroke=O,sw=1.6)+band([pit],6.5)+"".join(line(x,y,x,y+7,O,2)+circ(x,y,3.2,fill=D,sw=1.4) for x,y in [(51,46),(59,52),(55,38)])
    +dots([(22,12),(84,10),(55,16)],3.2,fill=D,stroke=O,sw=1.4),vb=(110,90),accent=VIOLET,detail=CORAL,fill2=MEM)
om="M9,44 H38 Q46,44 46,50 A16,16 0 1 0 64,50 Q64,44 72,44 H101"
add("sig_exocytosis","Exocytosis","vesicle fusion secretion release cargo secretory pathway",
    band([om],6.5)+circ(88,80,12.5,fill=F2,sw=2.3)+dots([(84,78),(92,77),(88,85)],2.8,fill=A,stroke=O,sw=1.3)
    +dots([(55,66),(48,60),(62,60),(55,46),(46,30),(64,26),(54,16),(72,36),(38,18),(56,32)],3,fill=A,stroke=O,sw=1.3),
    vb=(110,98),accent=CORAL,fill2=MEM)
ph="M5,95 V64 Q5,48 20,48 Q29,48 30,34 Q31,15 40,15 Q46,15 45,28 Q43,60 55,60 Q67,60 65,28 Q64,15 70,15 Q79,15 80,34 Q81,48 90,48 Q105,48 105,64 V95Z"
add("sig_phagocytosis","Phagocytosis (phagocytic cup)","engulfment macrophage neutrophil pathogen uptake phagosome pseudopod",
    g(path(ph)+rect(47,7,16,44,rx=8,fill=A,sw=2.3)+stroke("M55,7 q-6,-3 -2,-5",O,1.8)+dom(55,80,17,9,fill=D)+dots([(22,66),(88,68),(30,84)],4,fill=F2,stroke=O,sw=1.5),"translate(0 2)"),
    vb=(110,101),fill=LILAC,accent=GREEN,detail=VIOLET,fill2=CORAL)
ves=lambda y: circ(38,y,9.5,fill=F2,sw=2.2)+circ(38,y,3.6,fill=A,sw=1.4)
add("sig_transcytosis","Receptor-mediated transcytosis","transcytosis endothelium blood-brain barrier transferrin receptor shuttle vesicle transport",
    rect(8,28,94,54,rx=18)+dom(76,55,13,9.5,fill=D)+ves(27)+ves(55)+ves(83)+dots([(30,9),(46,11),(38,102)],3.6,fill=A,stroke=O,sw=1.4)
    +line(56,16,56,84,O,2.2,stroke_dasharray="4 5")+head(56,97,90,4.5),
    vb=(110,110),fill=PINK,accent=BLUE,detail=CORAL,fill2=CREAM)
# ================================================================== cell cycle
def carc(a0,a1,col): return stroke(arc(50,50,34,a0+2,a1-2),col,11.5,stroke_linecap="butt")
s=circ(50,50,34,fill=N,stroke=O,sw=16.5)+carc(-90,60,F)+carc(60,170,A)+carc(170,235,D)+carc(235,270,F2)
s+="".join(line(*pol(50,50,23,a),*pol(50,50,46,a),O,3.2) for a in (60,235,252))
s+=carrow(arc(50,50,13,-150,80),*pol(50,50,13,95),190,hs=4)
add("sig_cell_cycle","Cell cycle","G1 S G2 M phase checkpoint mitosis interphase proliferation",s,fill=LBLUE,accent=CORAL,detail=YELLOW,fill2=VIOLET)
add("sig_cyclin_cdk","Cyclin–CDK complex","cyclin dependent kinase CDK1 CDK2 CDK4 CDK6 cell cycle T-loop phosphorylation",
    blob(70,46,21,k=8,jit=.1,seed=6,fill=A,ry=27)+union([("e",36,30,17,14),("e",40,62,22,21)])+stroke("M26,45 q10,5 22,1",O,2,stroke_opacity=.45)+phos(55,48,4.6,D),
    vb=(100,92),fill=TEAL,accent=CORAL,detail=YELLOW)
add("sig_p53_tetramer","p53 tetramer on DNA","TP53 tumour suppressor transcription factor response element guardian of the genome",
    dna(6,114,84,7,3,c1=D,c2=F2)+line(52,30,60,22,O,2.5)+line(68,30,60,22,O,2.5)+dom(41,68,14,12.5)+dom(79,68,14,12.5)+dom(48,45,14,12.5)+dom(72,45,14,12.5)
    +union([("r",52,10,7,20,3.5),("r",61,10,7,20,3.5)],fill=A,sw=2),
    vb=(120,100),fill=TEAL,accent=CORAL,detail=BLUE,fill2=YELLOW)
# ================================================================== DNA transactions
bolt=[(70,5),(57,37),(65,37),(60,65),(75,30),(67,30),(74,5)]
add("sig_dsb","DNA double-strand break","DSB DNA damage gamma-H2AX irradiation genotoxic lesion",
    dna(6,52,36,8,1.5)+dna(80,126,36,8,1.5)+poly(bolt,fill=D,sw=2),vb=(132,70),fill=BLUE,accent=CORAL,detail=YELLOW)
ku=lambda x: ell(x,36,6.5,15,fill=N,stroke=O,sw=6.5)+ell(x,36,6.5,15,fill=N,stroke=D,sw=3)
add("sig_nhej","Repair by end joining (NHEJ)","non-homologous end joining Ku70 Ku80 DNA-PK ligase IV double-strand break repair",
    dna(6,56,36,8,1.5)+dna(76,126,36,8,1.5)+ku(48)+ku(84)+dom(66,36,10,12.5,fill=F2),vb=(132,70),fill=BLUE,accent=CORAL,detail=TEAL,fill2=YELLOW)
inv="M8,80 C34,80 40,62 46,48 Q50,38 60,38 H86"
s=strand("M6,24 H42 C52,24 54,8 66,8 C78,8 82,24 92,24 H124",F)+strand("M6,50 H124",F)+strand(inv,A)+head(93,38,0,4,O)
s+="".join(line(x,41,x,47,O,1.4) for x in (58,66,74,82))+"".join(line(x,27,x,47,O,1.4) for x in (14,24,34,104,114))
s+=dots([(13,80),(24,78),(33,72),(39,63),(44,53)],4.6,fill=D,stroke=O,sw=1.5)
add("sig_hr","Repair by homologous recombination (HR)","homology directed repair HDR RAD51 strand invasion D-loop BRCA1 BRCA2",s,vb=(130,92),fill=BLUE,accent=CORAL,detail=YELLOW)
s="".join(line(x,44,x,56,O,1.4) for x in (14,22,30,38))+strand("M8,43 H48 L122,14",F)+strand("M8,57 H48 L122,86",F)
s+=strand("M70,45 L122,25",A)+head(66,46.5,159,3.6)+strand("M122,75 L102,67",D)+strand("M94,64 L74,56",D)+hexa(52,50,11,fill=F2,sw=2.2)+circ(52,50,3.4,fill=O,stroke=None,fill_opacity=.5)
add("sig_replication_fork","Replication fork","DNA replication helicase leading lagging strand Okazaki fragment polymerase",s,vb=(130,100),fill=BLUE,accent=CORAL,detail=TEAL,fill2=YELLOW)
rna="M56,46 C50,30 40,38 34,28 C30,20 22,24 18,16"
add("sig_transcription","Transcription (Pol II and mRNA)","RNA polymerase II nascent transcript mRNA gene expression elongation CTD",
    dna(6,124,76,7,3.5,c1=D,c2=D)+strand(rna,A,3)+blob(66,64,23,k=9,jit=.08,seed=9,ry=19)+stroke("M48,66 Q66,56 84,66",O,2,stroke_opacity=.4)
    +circ(17,14,5,fill=F2,sw=1.8)+stroke("M88,54 q5,-9 10,-2 t10,-4 t8,-4",O,2.2),
    vb=(130,96),fill=TEAL,accent=CORAL,detail=BLUE,fill2=YELLOW)
add("sig_splicing","RNA splicing","spliceosome intron exon lariat pre-mRNA alternative splicing",
    strand("M40,20 H90",D,3,1.6)+rect(8,11,34,18,rx=4)+rect(88,11,34,18,rx=4,fill=A)+arrow(65,32,65,48,hs=4.5)
    +rect(14,60,34,18,rx=4)+rect(48,60,34,18,rx=4,fill=A)+strand("M90,90 Q100,86 104,76 C90,58 126,50 123,69 C121,82 108,83 104,76",D,3,1.6),
    vb=(130,98),fill=BLUE,accent=CORAL,detail=YELLOW)
chain=[(62,26),(66,17),(74,11),(84,10),(92,16),(95,26),(91,35)]
add("sig_translation","Translation","ribosome mRNA nascent polypeptide protein synthesis elongation",
    pline(chain,O,2)+dots(chain[1:],5,fill=F2,stroke=O,sw=1.7)
    +path("M27,68 C27,44 43,30 61,30 C80,30 93,44 93,64 C93,72 88,75 81,73 Q60,68 38,73 C31,75 27,73 27,68Z")
    +stroke(wave(5,80,115,2.5,5.5),D,3.5)+ell(60,93,31,12),
    vb=(120,110),fill=SKY,detail=CORAL,fill2=YELLOW)
L.icons[-1]["svg"]=L.icons[-1]["svg"].replace('rx="31" ry="12" fill="{{fill}}"','rx="31" ry="12" fill="{{accent}}"'); L.icons[-1]["colors"]["accent"]=BLUE
add("sig_chaperone","Chaperone-assisted folding","chaperonin GroEL GroES HSP60 TRiC barrel protein folding proteostasis",
    path("M24,42 Q24,16 50,16 Q76,16 76,42Z",fill=A,sw=2.4)+rect(20,40,60,31,rx=9)+rect(20,71,60,31,rx=9)
    +ell(50,56,19,10.5,fill=F2,sw=2)+stroke("M37,56 q3.5,-8 7,0 t7,0 t7,0 t5,-3",D,3)+ell(50,87,19,10.5,fill=F2,sw=2)
    +"".join(line(x,y,x,y+5,O,1.6,stroke_opacity=.4) for x in (27,73) for y in (48,56,80,88)),
    vb=(100,110),fill=TEAL,accent=VIOLET,detail=CORAL,fill2=CREAM)
# ================================================================== chromatin & epigenetics
s=""
for x,m in zip((18,37,56,75,94,113),(1,1,0,1,0,0)): s+=line(x,58,x,32,O,2.5)+circ(x,25,8,fill=A if m else F2,sw=2.3)
add("sig_cpg_methylation","CpG methylation","DNA methylation 5mC lollipop CpG island epigenetic silencing bisulfite",
    s+rect(5,56,121,10,rx=5),vb=(131,74),fill=BLUE,accent=SLATE,fill2=CREAM)
def nuc(x,y,r=13,sw=2.2):
    k=r/13.0
    return circ(x,y,r,sw=sw)+strand("M%s Q%s %s"%(P(x-r-2*k,y-3*k),P(x,y-9*k),P(x+r+2*k,y-3*k)),D,2.4*k,1.3)+strand("M%s Q%s %s"%(P(x-r-2*k,y+5*k),P(x,y-1*k),P(x+r+2*k,y+5*k)),D,2.4*k,1.3)
add("sig_histone_marks","Histone tail with marks","histone modification H3K27ac H3K4me3 acetylation methylation PTM epigenetic code",
    stroke("M56,42 q6,-14 16,-8 t16,-8 t16,-10",O,2.8)+nuc(38,60,27,2.4)+circ(73,33,6.5,fill=A,sw=2)+hexa(90,25,7,fill=F2)+circ(105,14,6.5,fill=A,sw=2),
    vb=(118,94),fill=LILAC,accent=CORAL,detail=BLUE,fill2=YELLOW)
add("sig_chromatin_open","Open chromatin","euchromatin accessible ATAC-seq active nucleosome free region transcription factor",
    g(strand("M6,44 C14,44 14,36 26,36 C40,36 52,48 72,44 C88,40 100,36 114,36 C126,36 128,44 136,44",D,2.6,1.4)+nuc(26,36)+nuc(114,36)+dom(70,36,13,9.5,fill=A),"translate(0 -12)"),
    vb=(142,48),fill=LILAC,accent=CORAL,detail=BLUE)
s=strand("M6,40 H20 M112,40 H124",D,2.6,1.4)+"".join(nuc(x,y) for x,y in [(24,30),(49,26),(74,30),(99,26)])+"".join(nuc(x,y) for x,y in [(36,52),(61,54),(86,52),(108,48)])
add("sig_chromatin_closed","Closed chromatin","heterochromatin compacted condensed silenced inaccessible nucleosome array",g(s,"translate(0 -4)"),vb=(130,72),fill=LILAC,detail=BLUE)
loop="M9,86 H38 C52,86 34,58 28,38 C22,10 88,10 82,38 C76,58 58,86 72,86 H101"
add("sig_enhancer_loop","Enhancer–promoter loop","cohesin loop extrusion CTCF TAD mediator chromatin looping 3D genome Hi-C",
    strand(loop,F,3.2,1.6)+rect(21,42,13,13,rx=3.5,fill=D,sw=2)+rect(76,42,13,13,rx=3.5,fill=F2,sw=2)+pline([(89,44),(96,38),(96,28)],O,2.2)+head(96,23,-90,3.6)
    +ell(55,73,19,8,fill=N,stroke=O,sw=7)+ell(55,73,19,8,fill=N,stroke=A,sw=3.4),
    vb=(110,96),fill=BLUE,accent=CORAL,detail=TEAL,fill2=YELLOW)
add("sig_telomere","Telomere and telomerase","telomere TERT TERC chromosome end shelterin repeat ageing senescence",
    strand("M90,40 H118",A,3,1.6)+rect(40,24,58,32,rx=16,fill=A)+rect(6,24,64,32,rx=16)+"".join(line(x,28,x,52,O,1.8,stroke_opacity=.45) for x in (76,83,90))
    +blob(114,44,14,k=8,jit=.1,seed=3,fill=D)+stroke("M106,47 q4,-6 8,0 t8,0",O,2),
    vb=(134,80),fill=BLUE,accent=YELLOW,detail=TEAL)
# ================================================================== metabolism
s=memb(5,160,36,58,r=3.6)+union([("r",12,26,17,42,7),("r",12,56,36,17,8)])+dom(64,62,9.5,11,fill=D)+dom(80,47,8,21)+dom(93,47,8,21)
s+=rect(107,28,20,38,rx=9,sw=2.3)+rect(134,30,22,32,rx=6,fill=A,sw=2.3)+rect(142,60,6,14,fill=A,sw=2.2)+circ(145,82,13,fill=A,sw=2.3)
s+=circ(54,47,4.2,fill=F2,sw=1.5)+circ(101,21,4.8,fill=F2,sw=1.5)
add("sig_respiratory_chain","Respiratory chain (complexes I–V)","electron transport chain OXPHOS oxidative phosphorylation mitochondria complex I II III IV ATP synthase",
    g(s,"translate(0 -8)"),vb=(165,92),fill=TEAL,accent=CORAL,detail=VIOLET,fill2=MEM)
add("sig_atp_synthase","ATP synthase","F1Fo ATPase complex V rotary motor proton gradient chemiosmosis",
    memb(5,95,22,46)+band(["M70,14 H85 V88 H72"],4.5,fill=D,sw=2)+rect(33,14,34,40,rx=6,sw=2.3)+"".join(line(x,18,x,50,O,1.6,stroke_opacity=.45) for x in (41.5,50,58.5))
    +rect(46.5,53,7,20,fill=D,sw=2.2)+dom(35,89,10.5,17)+dom(65,89,10.5,17)+dom(50,90,10.5,18,fill=A)+dots([(14,9),(24,6),(16,60),(24,66)],3.2,fill=A,stroke=O,sw=1.3),
    vb=(100,112),fill=TEAL,accent=CORAL,detail=VIOLET,fill2=MEM)
add("sig_tca_cycle","Glycolysis and TCA cycle","Krebs cycle citric acid glucose pyruvate central carbon metabolism",
    hexa(50,15,10,fill=A,sw=2.2,start=30)+arrow(50,27,50,37,hs=4)+circ(50,74,29,fill=N,stroke=O,sw=7)+circ(50,74,29,fill=N,stroke=F,sw=3.4)
    +ring(8,circ(50,45,5.6,fill=D,sw=1.8),50,74)+carrow(arc(50,74,12,-160,70),*pol(50,74,12,85),185,hs=4),
    vb=(100,114),fill=YELLOW,accent=BLUE,detail=CORAL)
add("sig_ros_burst","ROS burst","reactive oxygen species superoxide oxidative stress respiratory burst NADPH oxidase",
    poly(starpts(50,50,45,28,11),fill=A,sw=2.4)+union([("c",41,50,12.5),("c",59,50,12.5)],sw=2.2)+phos(73,37,3.4)+phos(27,63,3.4),
    fill=CREAM,accent=GOLD)
add("sig_hypoxia","Hypoxia (HIF)","HIF-1alpha low oxygen hypoxia inducible factor VHL response element",
    union([("c",22,22,11.5),("c",39,22,11.5)],fill=F2,sw=2.2)+arrow(62,8,62,36,hs=5.5,sw=3.2)
    +dna(6,104,84,6.5,3,c1=D,c2=D)+dom(43,65,16,14)+dom(68,65,16,14,fill=A),
    vb=(110,100),fill=TEAL,accent=CORAL,detail=BLUE,fill2=SKY)
# ================================================================== immune scenes & tissue vignettes
apc=smooth(starpts(46,50,42,25,7,start=-90+12.9+51.43*0),closed=True)
add("sig_antigen_presentation","Antigen presentation (APC–T cell)","dendritic cell T cell priming immunological synapse MHC TCR",
    path(apc)+dom(44,52,14,12,fill=D)+cell(118,50,25,fill=A,nfill=D,nr=.62,dx=3)+rect(84,54,10,9,rx=3,fill=F2,sw=2),
    vb=(150,100),fill=LILAC,accent=SKY,detail=VIOLET,fill2=CORAL)
s=ell(55,50,49,43)+ell(55,50,39,34,fill=F2,sw=2)+path("M55,16 A39,34 0 0 0 55,84Z",fill=A,stroke=None,fill_opacity=.55)+line(55,16,55,84,O,1.6,stroke_dasharray="3 4")
s+=dots([(40,30),(30,44),(43,48),(32,60),(44,66),(48,36),(24,52)],4.6,fill=D,stroke=O,sw=1.5)+dots([(66,30),(84,42),(68,70),(84,62)],4.6,fill=F,stroke=O,sw=1.5)
s+=poly(starpts(72,50,10,4,6),fill=A,sw=1.8)
add("sig_germinal_centre","Germinal centre reaction","germinal center dark zone light zone B cell affinity maturation somatic hypermutation follicular dendritic Tfh",s,vb=(110,100),fill=LBLUE,accent=VIOLET,detail=BLUE,fill2=CREAM)
def yab(x,fill,sc=.86): return g(rot(rect(45.5,6,9,34,rx=4.5,fill=fill,sw=2.6),-36,50,40)+rot(rect(45.5,6,9,34,rx=4.5,fill=fill,sw=2.6),36,50,40)+rect(45.5,33,9,40,rx=4.5,fill=fill,sw=2.6),"translate(%s 2) scale(%s)"%(n(x-50*sc),sc))
add("sig_class_switch","Antibody class switching","isotype switch recombination CSR IgM IgG IgA IgE AID B cell",
    yab(25,F)+arrow(48,36,60,36,hs=4)+yab(80,A)+arrow(103,36,115,36,hs=4)+yab(135,D),vb=(160,70),fill=BLUE,accent=CORAL,detail=TEAL)
s="".join(line(a,b,c,d,O,2.4) for a,b,c,d in [(55,17,32,52),(55,17,78,52),(32,52,16,89),(32,52,42,89),(78,52,68,89),(78,52,94,89)])
s+=cell(55,17,12)+cell(32,52,12)+cell(78,52,12)+"".join(cell(x,89,11) for x in (16,42,68,94))
add("sig_clonal_expansion","Clonal expansion","clonal selection lymphocyte proliferation clone lineage T cell B cell",s,vb=(110,104),fill=LBLUE,accent=BLUE)
en=lambda x,w: rect(x,62,w,15,rx=7.5,fill=F2,sw=2.2)+ell(x+w/2.0,69.5,7,3.2,fill=O,stroke=None,fill_opacity=.35)
add("sig_extravasation","Leukocyte extravasation","rolling adhesion transmigration diapedesis endothelium selectin integrin homing",
    g(en(5,46)+en(53,46)+en(125,40)+carrow("M22,20 Q64,10 98,28",103,32,38,hs=4.5)
    +cell(26,47,13.5,nr=.55)+dom(77,53.5,17,8.5)+dom(77,53,8,4.2,fill=A,sw=1.8)+dom(112,68,9,24)+dom(112,68,4.5,11,fill=A,sw=1.8),"translate(0 -9)"),
    vb=(170,92),fill=LBLUE,accent=BLUE,fill2=PINK)
add("sig_cytokine_storm","Cytokine storm","cytokine release syndrome CRS hyperinflammation IL-6 systemic",
    ring(8,line(50,26,50,31,O,2.2))+ring(8,circ(50,18,5,fill=A,sw=1.7))+ring(8,circ(50,7.5,3.8,fill=D,sw=1.5),start=22.5)+ring(8,circ(50,27,2.6,fill=D,sw=1.2),start=22.5)
    +cell(50,50,17,nfill=F2,nr=.55),fill=LBLUE,accent=CORAL,detail=YELLOW,fill2=BLUE)
hw=lambda x: stroke("M%s,30 q-5,-5.5 0,-11 t0,-11"%n(x),O,2.4)
add("sig_inflammation","Inflammation site","swelling redness heat oedema inflamed tissue lesion",
    hw(41)+hw(55)+hw(69)+path("M18,66 Q55,12 92,66Z",fill=A,sw=2.4)+rect(6,62,98,22,rx=7)+dots([(44,52),(60,48),(54,60),(68,58)],4,fill=F2,stroke=O,sw=1.5),
    vb=(110,90),fill=PEACH,accent=CORAL,fill2=LBLUE)
tc=[(52,52,15),(73,56,14),(59,74,14),(40,70,12),(78,76,11)]
s=band(["M11,18 Q40,7 62,20"],8,fill=F2)+"".join(circ(x,y,r,sw=2.3)+circ(x+1,y+1,r*.42,fill=O,stroke=None,fill_opacity=.35) for x,y,r in tc)
s+="".join(cell(x,y,7.5,fill=A,nfill=O,nr=.45,sw=1.8) for x,y in [(22,40),(98,36),(104,90),(28,96)])
sp=lambda x,y,a: rot(path("M%s Q%s %s Q%s %sZ"%(P(x-15,y),P(x,y-8),P(x+15,y),P(x,y+8),P(x-15,y)),fill=D,sw=2),a,x,y)
s+=sp(92,14,-18)+sp(16,70,70)
add("sig_tme","Tumour microenvironment","TME tumor infiltrating lymphocytes stroma CAF vasculature immune infiltrate",s,vb=(116,108),fill=LILAC,accent=SKY,detail=YELLOW,fill2=RED)
sprout=["M13,90 H97","M56,90 Q50,62 62,40"]
add("sig_angiogenic_sprout","Angiogenic sprout","angiogenesis tip cell stalk cell VEGF neovascularisation vessel sprouting",
    "".join(line(64,36,x,y,O,2) for x,y in [(54,18),(64,14),(76,18),(82,28)])+band(sprout,15,fill=F)+stroke(sprout[0],F2,5)+stroke("M56,88 Q51,64 61,46",F2,5)
    +circ(64,35,9.5,fill=A,sw=2.3)+dots([(22,14),(40,6),(88,8),(98,22),(30,28),(12,34)],3.4,fill=D,stroke=O,sw=1.3),
    vb=(110,104),fill=PINK,accent=CORAL,detail=YELLOW,fill2=RED)
tcell=lambda x,y,r: circ(x,y,r,sw=2.2)+circ(x+.8,y+.8,r*.42,fill=O,stroke=None,fill_opacity=.35)
add("sig_metastasis","Metastasis cascade","invasion intravasation circulating tumour cell CTC extravasation colonisation secondary tumor",
    "".join(tcell(*c) for c in [(22,24,13),(42,28,12),(28,44,12),(47,47,10)])+band(["M22,80 H148"],14,fill=F2)
    +carrow("M52,60 Q56,66 58,70",59,73,70,hs=4)+"".join(tcell(x,80,5.6) for x in (66,86,106))+carrow("M118,72 Q124,62 128,54",130,50,-62,hs=4)
    +"".join(tcell(*c) for c in [(140,34,10.5),(153,22,8.5),(126,25,7.5)]),
    vb=(170,96),fill=LILAC,fill2=RED)
s=ring(7,dom(55,15,14.5,9.5,fill=F2,sw=2.2),55,55)+band([arc(55,55,30,25,125)],8,fill=D,sw=2)
s+=circ(55,55,26)+circ(55,55,16.5,fill=A,sw=2.2)+"".join(line(*pol(55,55,16.5,a),*pol(55,55,26,a),O,2.6) for a in (-70,110))+ell(55,55,8,5.5,fill=O,stroke=None,fill_opacity=.3)
add("sig_bbb","Blood–brain barrier","BBB neurovascular unit endothelium tight junction pericyte astrocyte endfeet capillary",s,vb=(110,110),fill=PINK,accent=RED,detail=YELLOW,fill2=LILAC)
bac=lambda x,y,a: rot(rect(x-12,y-5.5,24,11,rx=5.5,sw=2.2),a,x,y)
add("sig_quorum_sensing","Quorum sensing in a biofilm","autoinducer AHL bacterial communication biofilm matrix density signalling",
    blob(55,50,45,k=11,jit=.08,seed=5,ry=40,fill=F2,sw=2.3)+bac(34,34,-25)+bac(72,30,15)+bac(52,56,5)+bac(30,68,30)+bac(78,68,-30)
    +dots([(52,36),(44,46),(66,46),(54,74),(40,82),(88,48),(20,50),(62,84),(56,18),(92,22),(100,60),(10,24)],2.8,fill=A,stroke=O,sw=1.2),
    vb=(110,100),fill=TEAL,accent=CORAL,fill2=LGREEN)
L.save()
