from lib import *
L=Lib("Molecules & nucleic acids",30,"molecules.json"); add=L.add
DV="#5B5BA8"; STEEL="#C9D1DC"
def helix(x0,x1,c,a,per,w=4.5,sw=1.7,c1=F,c2=A,rung=D,ph=0,rungs=True):
    T0=ph; T1=ph+2*math.pi*per
    X=lambda t: x0+(x1-x0)*(t-T0)/(T1-T0)
    s=""
    if rungs:
        k=math.floor(T0/math.pi)
        while k*math.pi<T1:
            for f in (1/4,1/2,3/4):
                t=(k+f)*math.pi
                if T0+.2<t<T1-.2: s+=line(X(t),c+a*math.sin(t),X(t),c-a*math.sin(t),rung,2.4,stroke_linecap="butt")
            k+=1
    ts=[T0+(T1-T0)*j/(per*16) for j in range(int(per*16)+1)]
    p1=smooth([(X(t),c+a*math.sin(t)) for t in ts],closed=False); p2=smooth([(X(t),c-a*math.sin(t)) for t in ts],closed=False)
    s+=stroke(p2,O,w+2*sw)+stroke(p2,c2,w)+stroke(p1,O,w+2*sw)+stroke(p1,c1,w)
    m=math.ceil(T0/math.pi)
    while m*math.pi<T1:
        if m%2==1 and T0<m*math.pi-.8 and m*math.pi+.8<T1:
            tt=[m*math.pi-.8+1.6*j/8 for j in range(9)]
            pp=smooth([(X(t),c-a*math.sin(t)) for t in tt],closed=False)
            s+=stroke(pp,O,w+2*sw,stroke_linecap="butt")+stroke(pp,c2,w,stroke_linecap="butt")
        m+=1
    return s
def ladder(x0,x1,y0,y1,k,w=4,sw=1.7,c1=F,c2=F,cols=(A,D),half=True):
    s=""
    for i in range(k):
        x=x0+6+(x1-x0-12)*i/(k-1); ym=(y0+y1)/2
        if half:
            s+=line(x,y0,x,ym,cols[i%2],3,stroke_linecap="butt")+line(x,ym,x,y1,cols[(i+1)%2],3,stroke_linecap="butt")
        else: s+=line(x,y0,x,y1,cols[i%len(cols)],2.6,stroke_linecap="butt")
    o1,f1=tubes(["M%s,%s H%s"%(n(x0),n(y0),n(x1))],w,c1,sw); o2,f2=tubes(["M%s,%s H%s"%(n(x0),n(y1),n(x1))],w,c2,sw)
    return s+o1+f1+o2+f2
def memb(x0,x1,yt,yb,r=3.6,col=F2):
    k=int((x1-x0)/(2*r+0.5)); s=""
    for i in range(k):
        x=x0+r+(x1-x0-2*r)*i/(k-1)
        s+=line(x,yt,x,yt+(yb-yt)*.42,O,1.3)+line(x,yb,x,yb-(yb-yt)*.42,O,1.3)
    for i in range(k):
        x=x0+r+(x1-x0-2*r)*i/(k-1)
        s+=circ(x,yt,r,fill=col,sw=1.4)+circ(x,yb,r,fill=col,sw=1.4)
    return s
MEM="#F2B5A4"
# ---------- nucleic acids
add("mol_dna_helix","DNA double helix","dsDNA genome double strand nucleic acid horizontal",helix(8,152,30,17,2.5),vb=(160,60),fill=BLUE,accent=CORAL,detail=YELLOW)
add("mol_dna_helix_vertical","DNA double helix (vertical)","dsDNA genome double strand nucleic acid vertical",
    g(helix(8,152,30,17,2.5),"translate(60 0) rotate(90)"),vb=(60,160),fill=BLUE,accent=CORAL,detail=YELLOW)
add("mol_dna_ladder","DNA segment","dsDNA ladder base pairs fragment linear",ladder(9,131,13,43,10,w=5,sw=1.8),vb=(140,56),fill=BLUE,accent=CORAL,detail=YELLOW)
s=circ(50,50,36,fill=N,stroke=O,sw=12.5)+circ(50,50,36,fill=N,stroke=F,sw=8.5)
s+=stroke(arc(50,50,36,-75,15),O,15.5,stroke_linecap="butt")+stroke(arc(50,50,36,-73,13),A,11.5,stroke_linecap="butt")
s+=stroke(arc(50,50,36,125,165),O,12.5,stroke_linecap="butt")+stroke(arc(50,50,36,127,163),D,8.5,stroke_linecap="butt")
s+=circ(50,50,36,fill=N,stroke=O,sw=1.2,stroke_opacity=.45)
add("mol_plasmid","Plasmid","vector circular DNA insert construct backbone cloning",s,fill=BLUE,accent=CORAL,detail=YELLOW)
s=ladder(6,154,46,58,14,w=4,sw=1.6,cols=(O,O),half=False)[:0]
o,f=tubes(["M8,52 H152"],7,F,1.8)
s=o+f+path("M64,42 H122 L136,52 L122,62 H64 Z",fill=A,sw=2.2)
s+=stroke("M40,48 V20 H58",D,4)+poly([(56,12),(56,28),(70,20)],fill=D,stroke=D,sw=2)
add("mol_gene","Gene with promoter","promoter TSS transcription start ORF coding sequence locus",s,vb=(160,72),fill=BLUE,accent=CORAL,detail=TEAL)
wv=wave(22,25,128,6,3.5)
o,f=tubes([wv],4,F,1.7)
s=o+f+circ(15,25,8.5,fill=A,sw=2)+"".join(circ(133+8.2*i,25,4.6,fill=D,sw=1.6) for i in range(4))
add("mol_mrna","mRNA","messenger RNA transcript cap polyA tail",s,vb=(166,50),fill=CORAL,accent=DV,detail=YELLOW)
d="M46,12 V44 Q46,48 42,48 H28 A11,11 0 1 0 28,56 H42 Q46,56 46,60 V80 A11,11 0 1 0 54,80 V60 Q54,56 58,56 H72 A11,11 0 1 0 72,48 H58 Q54,48 54,44 V5"
o,f=tubes([d],3.6,F,1.7)
r="".join(line(46,y,54,y,D,2) for y in (18,25,32,39))+"".join(line(x,48,x,56,D,2) for x in (31,37))+"".join(line(x,48,x,56,D,2) for x in (63,69))+"".join(line(46,y,54,y,D,2) for y in (64,70,76))
r+=line(44,101.5,43,107,A,3)+line(50,102.5,50,108.5,A,3)+line(56,101.5,57,107,A,3)
add("mol_trna","tRNA","transfer RNA cloverleaf anticodon translation",g(r+o+f+circ(54,3,5,fill=A,sw=1.8),"translate(0 6)"),vb=(100,120),fill=CORAL,accent=DV,detail=YELLOW)
o1,f1=tubes(["M8,14 H96"],4.5,F,1.7); o2,f2=tubes(["M24,32 H112"],4.5,A,1.7)
add("mol_sirna","siRNA / miRNA duplex","small interfering RNA microRNA RNAi dsRNA duplex",
    "".join(line(x,14,x,32,D,2.6) for x in range(30,95,8.0.__int__()))+o1+f1+o2+f2,vb=(120,46),fill=CORAL,accent=DV,detail=YELLOW)
d="M46,70 H52 V34 A9,9 0 1 1 60,34 V70 H72 V50 A6,6 0 1 1 80,50 V70 H88 V56 A5,5 0 1 1 96,56 V70 H104"
o1,f1=tubes([d],4,F,1.7); o2,f2=tubes(["M8,70 H46"],4,A,1.7)
add("mol_grna","Guide RNA","sgRNA gRNA CRISPR spacer scaffold crRNA",
    line(56,40,56,64,D,2)[:0]+"".join(line(52,y,60,y,D,2) for y in (40,48,56,64))+o1+f1+o2+f2,vb=(112,84),fill=TEAL,accent=CORAL,detail=YELLOW)
# Cas9
o,f=mcircs([(60,60,29),(94,68,25)])
hp="M102,70 Q110,64 110,50 V26 A7,7 0 1 1 120,26 V46"
s=ladder(6,144,68,76,18,w=3,sw=1.5,c1=A,c2=A,cols=(O,),half=False)+o+f
s+=stroke("M40,68 Q72,40 106,68",O,2.4)+stroke("M40,76 H106",O,2.4)+"".join(line(x,70,x,76,O,1.5) for x in range(50,102,7))
s+=stroke("M48,70 H102 Q110,64 110,50 V26 A7,7 0 1 1 120,26 V46",D,3.6)
s+=poly([(52,30),(60,30),(56,38)],fill=F2,sw=1.6)[:0]
add("mol_cas9","Cas9–gRNA complex","CRISPR Cas9 RNP nuclease genome editing sgRNA",s,vb=(150,104),fill=SKY,accent=BLUE,detail=CORAL)
o,f=mcircs([(54,32,17),(86,32,17)],F2)
add("mol_transcription_factor","Transcription factor on DNA","TF DNA binding protein enhancer promoter regulator",
    helix(8,132,60,12,2.5,w=4,sw=1.6)+o+f+stroke("M66,26 q4,6 8,0",O,2,stroke_opacity=.5),vb=(140,82),fill=BLUE,accent=CORAL,detail=YELLOW,fill2=TEAL)
o,f=mcircs([(76,56,29),(102,60,20),(50,62,19)])
s=ladder(6,144,58,66,18,w=3,sw=1.5,c1=A,c2=A,cols=(O,),half=False)+o+f
s+=stroke("M44,58 Q76,40 110,58",O,2.4)+stroke("M44,66 Q76,84 110,66",O,2.4)
ow,fw=tubes(["M88,66 Q70,62 62,44 T36,10"],3.5,D,1.6)
add("mol_rna_polymerase","RNA polymerase","Pol II transcription RNAP elongation nascent RNA",s+ow+fw,vb=(150,100),fill=TEAL,accent=BLUE,detail=CORAL)
# ---------- proteins
o,f=mcircs([(42,44,24),(62,40,20),(60,62,22),(38,64,16)])
add("mol_protein","Protein","globular protein polypeptide generic folded",
    o+f+stroke("M30,40 q6,-10 14,-4",O,2.2,stroke_opacity=.4)+stroke("M56,66 q8,6 14,-4",O,2.2,stroke_opacity=.4)+stroke("M58,34 q6,-2 8,4",O,2.2,stroke_opacity=.4),fill=TEAL)
add("mol_protein_complex","Protein complex","multimer subunits oligomer heteromer assembly",
    circ(36,38,24)+circ(66,36,20,fill=A)+circ(64,66,22,fill=D)+circ(34,68,17,fill=F2),fill=TEAL,accent=VIOLET,detail=CORAL,fill2=YELLOW)
add("mol_enzyme_substrate","Enzyme and substrate","lock and key active site catalysis binding",
    path("M10,50 C10,24 30,10 52,10 C68,10 80,18 86,30 L62,43 Q54,50 62,57 L86,70 C80,82 68,90 52,90 C30,90 10,76 10,50Z")
    +path("M108,33 L78,46 Q71,50 78,54 L108,67 Q114,50 108,33Z",fill=A),vb=(120,100),fill=TEAL,accent=CORAL)
o,f=mcircs([(40,30,17),(40,64,25)])
add("mol_kinase","Kinase","phosphorylation ATP enzyme signalling phosphotransferase",
    o+f+stroke("M24,44 q8,6 18,2",O,2.2,stroke_opacity=.45)+dots([(64,43),(74,40),(84,37)],5.4,fill=A,stroke=O,sw=1.7),fill=VIOLET,accent=YELLOW)
add("mol_phosphate","Phosphate group","phosphorylation PO4 phospho P",
    circ(50,50,38)+stroke("M41,72 V30 H53 Q65,30 65,41 Q65,52 53,52 H41",O,6.5),fill=YELLOW)
ub=[(58,50),(78,36),(98,24),(118,12)]
s="".join(line(ub[i][0],ub[i][1],ub[i+1][0],ub[i+1][1],O,3) for i in range(3))+line(38,58,58,50,O,3)
o,f=mcircs([(24,58,16),(38,70,13)])
s+=o+f+"".join(circ(x,y,10.5,fill=A,sw=2.2) for x,y in ub)
add("mol_ubiquitin_chain","Ubiquitin chain","ubiquitination polyubiquitin Ub degradation tag",g(s,"translate(0 6)"),vb=(134,96),fill=TEAL,accent=CORAL)
def igg(star=False):
    oh,fh=tubes(["M46,102 V58 L21,24","M54,102 V58 L79,24"],7,F,2.2)
    ol,fl=tubes(["M11.5,31 L27.5,52.5","M88.5,31 L72.5,52.5"],6,A,2.2)
    return line(46,68,54,68,O,2.2)+line(46,78,54,78,O,2.2)+oh+ol+fh+fl
add("mol_antibody","Antibody (IgG)","immunoglobulin IgG mAb monoclonal heavy light chain",g(igg(),"translate(0 -7)"),vb=(100,106),fill=BLUE,accent=CORAL)
star=poly(starpts(84,16,13,6,5),fill=D,sw=1.8)
add("mol_antibody_labeled","Labelled antibody","fluorescent conjugated secondary antibody fluorophore tag immunostaining",g(igg()+star,"translate(0 3)"),vb=(104,116),fill=BLUE,accent=CORAL,detail="#F2C14E")
oy,fy=tubes(["M55,43 V29 L47,15","M55,29 L63,15"],4.2,F,1.8)
add("mol_igm","IgM pentamer","immunoglobulin IgM pentameric antibody",
    ring(5,oy,55,55)+ring(5,fy,55,55)+circ(55,55,13,fill=A,sw=2.2),vb=(110,110),fill=BLUE,accent=CORAL)
add("mol_fab","Fab fragment","antibody fragment antigen binding scFv",
    rot(rect(15,12,18,36,rx=9)+rect(15,52,18,36,rx=9)+rect(37,12,18,36,rx=9,fill=A)+rect(37,52,18,36,rx=9,fill=A)+line(33,70,37,70,O,2.2),0,35,50),vb=(70,100),fill=BLUE,accent=CORAL)
add("mol_nanobody","Nanobody","VHH single domain antibody sdAb camelid",
    stroke("M20,24 q3,-14 8,0",D,3.5)+stroke("M27,20 q3,-14 8,0",D,3.5)+stroke("M34,24 q3,-14 8,0",D,3.5)+rect(14,20,34,56,rx=17)
    +stroke("M24,36 V60",O,2,stroke_opacity=.4)+stroke("M31,34 V62",O,2,stroke_opacity=.4)+stroke("M38,36 V60",O,2,stroke_opacity=.4),vb=(62,86),fill=BLUE,detail=CORAL)
add("mol_antigen","Antigen","epitope immunogen target",
    poly([(50,6),(38,30),(62,30)],fill=A,sw=2.2)+rot(rect(72,38,18,18,rx=2,fill=A,sw=2.2),20,76,50)+circ(26,74,11,fill=A,sw=2.2)+circ(64,82,8,fill=A,sw=2.2)[:0]
    +blob(50,54,27,k=8,jit=.08,seed=4),fill=YELLOW,accent=CORAL)
# ---------- membrane proteins
add("mol_receptor","Membrane receptor","single-pass transmembrane receptor cell surface",
    memb(6,94,60,82)+rect(44,46,12,50,rx=6,sw=2.2)+rot(ell(38,30,10,19,sw=2.2),-22,38,30)+rot(ell(62,30,10,19,sw=2.2),22,62,30)+ell(50,104,13,9,fill=A,sw=2.2),
    vb=(100,120),fill=TEAL,accent=VIOLET,fill2=MEM)
xs=[19+13.6*i for i in range(7)]
s=memb(5,115,42,74)
for i in range(6):
    xa=xs[i];xb=xs[i+1]
    s+=stroke("M%s,%s Q%s,%s %s,%s"%(n(xa),86,n((xa+xb)/2),101,n(xb),86),D,3.2) if i%2==0 else stroke("M%s,%s Q%s,%s %s,%s"%(n(xa),30,n((xa+xb)/2),15,n(xb),30),D,3.2)
s+=stroke("M19,30 Q19,16 10,10",D,3.2)+stroke("M%s,86 q0,10 8,14"%n(xs[6]),D,3.2)
s+="".join(rect(x-4.6,28,9.2,60,rx=4.6,sw=2) for x in xs)
add("mol_gpcr","GPCR","G protein-coupled receptor seven transmembrane 7TM",s,vb=(120,110),fill=TEAL,detail=VIOLET,fill2=MEM)
s=memb(6,114,66,86)
for x,sg in ((45,-1),(75,1)):
    s+=rect(x-3.5,54,7,44,rx=3.5,sw=2)+rot(ell(x,36,9.5,21,sw=2.2),-8*sg,x,36)+ell(x+2*sg,108,10.5,13,sw=2.2)+circ(x+17*sg,112,6,fill=D,sw=1.7)
s+=ell(60,16,13,8.5,fill=A,sw=2.2)
add("mol_rtk","Receptor tyrosine kinase dimer","RTK EGFR growth factor receptor dimerization phosphorylation",s,vb=(120,128),fill=TEAL,accent=CORAL,detail=YELLOW,fill2=MEM)
add("mol_ion_channel","Ion channel","pore channel gating potassium sodium calcium ion flux",
    memb(5,105,44,68)+rect(28,24,21,64,rx=9,sw=2.2)+rect(61,24,21,64,rx=9,sw=2.2)
    +dots([(55,12),(55,40),(55,62),(55,100),(42,10),(68,8)],4.6,fill=A,stroke=O,sw=1.6),vb=(110,110),fill=VIOLET,accent=YELLOW,fill2=MEM)
add("mol_transporter","Transporter","carrier SLC ABC pump membrane transport",
    g(memb(5,105,48,72)+rot(rect(34,24,18,66,rx=9,sw=2.2),-13,43,90)+rot(rect(58,24,18,66,rx=9,sw=2.2),13,67,90)
    +poly(regpts(55,40,7.5,6),fill=A,sw=1.7)+poly(regpts(55,12,7.5,6),fill=A,sw=1.7),"translate(0 7)"),vb=(110,110),fill=TEAL,accent=CORAL,fill2=MEM)
# ---------- small molecules
hx=regpts(46,56,23,6)
inner=regpts(46,56,16.5,6)
s=line(*pol(46,56,23,-30),*pol(46,56,42,-30),O,2.6)+line(*pol(46,56,23,150),*pol(46,56,38,150),O,2.6)
s+=poly(hx,sw=2.6)+"".join(line(*inner[i],*inner[i+1],O,2.2) for i in (0,2,4))
s+=circ(*pol(46,56,45,-30),8,fill=A,sw=2.2)+circ(*pol(46,56,40,150),6.5,fill=D,sw=2.2)
add("mol_ligand","Small molecule / ligand","compound drug inhibitor agonist chemical metabolite",s,fill=LBLUE,accent=CORAL,detail=TEAL)
add("mol_pill","Tablet","drug pill medicine therapeutic compound treatment",
    path("M10,46 V56 A40,26 0 0 0 90,56 V46Z")+path("M10,46 V56 A40,26 0 0 0 90,56 V46Z",fill=O,stroke=None,fill_opacity=.18)+ell(50,46,40,26)+line(24,46,76,46,O,2.5,stroke_opacity=.6),fill=LBLUE)
add("mol_capsule","Capsule","drug pill medicine therapeutic treatment",
    rot(rect(12,33,76,34,rx=17)+path("M50,33 H29 A17,17 0 0 0 29,67 H50Z",fill=A)+stroke("M58,41 H70 Q76,41 78,46",F2,3,stroke_opacity=.7),-40),fill=LBLUE,accent=CORAL,fill2=CREAM)
ps=[(17,54),(39,54),(61,54)]
rib=regpts(92,56,14.5,5)
pent=[(124.7,21.5),(124.7,34.5),(113,38.5),(105.5,28),(113,17.5)]
s=line(17,54,72,54,O,2.6)+line(72,54,rib[4][0],rib[4][1],O,2.6)+line(rib[1][0],rib[1][1],113,38.5,O,2.6)
s+="".join(circ(x,y,10.5,fill=D,sw=2.2) for x,y in ps)+poly(rib,fill=A,sw=2.2)+poly(regpts(136,28,13,6),sw=2.2)+poly(pent,sw=2.2)
add("mol_atp","ATP","adenosine triphosphate energy nucleotide phosphate",s,vb=(156,80),fill=BLUE,accent=CORAL,detail=YELLOW)
s=line(16,46,36,46,O,2.6)+line(rib:=0 or 62,34,74,22,O,2.6) if False else ""
rib=regpts(52,50,15,5)
s=line(17,48,rib[4][0],rib[4][1],O,2.6)+line(rib[1][0],rib[1][1],80,28,O,2.6)+circ(17,48,11,fill=D,sw=2.2)+poly(rib,fill=A,sw=2.2)+rect(72,12,30,20,rx=5,sw=2.2)
add("mol_nucleotide","Nucleotide","dNTP NTP base sugar phosphate building block",s,vb=(110,76),fill=BLUE,accent=CORAL,detail=YELLOW)
hx=regpts(50,54,25,6,start=0)
s=""
for a,l in ((0,13),(60,12),(120,12),(180,13)):
    p=pol(50,54,25,a); q=(p[0]+(l if a in (0,) else -l if a==180 else 0), p[1]+(0 if a in (0,180) else l))
    s+=line(*p,*q,O,2.4)+circ(*q,4.2,fill=D,sw=1.6)
p=pol(50,54,25,240); s+=line(*p,p[0],p[1]-14,O,2.4)+circ(p[0],p[1]-17,5.5,fill=D,sw=1.6)
s+=poly(hx,sw=2.6)+circ(*pol(50,54,25,-60),7,fill=A,sw=2.2)
add("mol_glucose","Glucose","sugar hexose monosaccharide carbohydrate glycan ring",s,fill=LBLUE,accent=CORAL,detail=TEAL)
cols=[F,A,D,F2]
pts=[(15+17*i, 20 if i%2==0 else 36) for i in range(8)]
add("mol_peptide","Peptide / amino-acid chain","polypeptide amino acids residues sequence unfolded",
    pline(pts,O,3)+"".join(circ(x,y,8.6,fill=cols[i%4],sw=2) for i,(x,y) in enumerate(pts)),vb=(150,56),fill=TEAL,accent=CORAL,detail=YELLOW,fill2=VIOLET)
# steroid
r=16; h=r*math.cos(math.radians(30))
A_=(24,56); B_=(24+2*h,56); C_=(24+3*h,56-1.5*r)
x=C_[0]+h
pent=[(x,C_[1]-r/2),(x,C_[1]+r/2),(x+15,C_[1]+r/2+5),(x+24.5,C_[1]),(x+15,C_[1]-r/2-5)]
s=line(*pol(*A_,r,150),*pol(*A_,r+10,150),O,2.6)+line(pent[4][0],pent[4][1],pent[4][0]+4,pent[4][1]-10,O,2.6)
s+="".join(poly(regpts(*c,r,6),sw=2.4) for c in (A_,B_,C_))+poly(pent,sw=2.4)
s+=circ(*pol(*A_,r+12,150),5,fill=A,sw=1.8)+circ(pent[4][0]+5,pent[4][1]-12,5,fill=A,sw=1.8)
add("mol_hormone","Steroid hormone","hormone steroid cortisol estrogen testosterone cholesterol sterol",g(s,"translate(12 4)"),vb=(126,88),fill=YELLOW,accent=CORAL)
add("mol_cytokine","Cytokines","chemokine interleukin secreted factors signalling molecules",
    "".join(circ(x,y,r,fill=c,sw=2.2) for x,y,r,c in [(28,30,12,F),(64,22,8,A),(74,54,13,F),(42,66,9,A),(16,60,6,D),(52,44,6,D),(72,84,7,A),(88,26,5,D),(28,88,5.5,F)]),fill=VIOLET,accent=CORAL,detail=YELLOW)
add("mol_growth_factor","Growth factor","dimer ligand EGF VEGF FGF mitogen",
    rot(ell(38,50,15,30),-22,38,50)+rot(ell(62,50,15,30,fill=A),22,62,50)+stroke("M44,40 Q50,50 44,60",O,2,stroke_opacity=.4),fill=TEAL,accent=YELLOW)
# ---------- lipid particles
add("mol_lipid_nanoparticle","Lipid nanoparticle","LNP mRNA delivery vaccine formulation",
    fit(ring(10,stroke("M50,11 q-3,-2.5 0,-4.5 t0,-4",D,2.2),start=18)+ring(20,circ(50,15,4.4,sw=1.5))+circ(50,50,31.5,fill=F2,sw=2)
    +stroke("M30,42 q5,-8 10,0 t10,0 t10,0",A,3)+stroke("M36,58 q5,-8 10,0 t10,0 t10,0",A,3)+stroke("M42,72 q4,-6 8,0 t8,0",A,3)+stroke("M40,28 q4,-6 8,0 t8,0",A,3),.93),
    fill=MEM,accent=CORAL,detail=TEAL,fill2=CREAM)
add("mol_liposome","Liposome","lipid vesicle bilayer delivery encapsulation",
    circ(50,50,19,fill=A,stroke=None)+ring(26,line(50,12,50,20,O,1.4))+ring(14,line(50,27,50,21,O,1.4))+ring(26,circ(50,9.5,4,sw=1.5))+ring(14,circ(50,30.5,4,sw=1.5)),fill=MEM,accent=LBLUE)
add("mol_micelle","Micelle","detergent surfactant amphiphile lipid",
    ring(14,line(50,18,50,40,O,1.8))+ring(14,circ(50,13.5,6.6,sw=1.8)),fill=MEM)
# ---------- PCR / tools
o1,f1=tubes(["M8,40 H142"],4.5,F,1.7); o2,f2=tubes(["M14,20 H56"],4.5,A,1.7)
add("mol_primer_template","Primer and template","PCR primer annealing extension oligonucleotide polymerase",
    "".join(line(x,20,x,40,O,1.6) for x in range(18,56,7))+o1+f1+o2+f2+poly([(56,12.5),(56,27.5),(68,20)],fill=A,sw=1.7)+line(76,20,128,20,A,3,stroke_dasharray="5 5"),vb=(150,54),fill=BLUE,accent=CORAL)
def frag(x,y):
    return g(ladder(0,74,0,11,9,w=3.6,sw=1.5,c1=F,c2=F,cols=(O,),half=False)+stroke("M0,0 H16",A,3.6)+stroke("M58,11 H74",A,3.6),"translate(%s %s)"%(x,y))
add("mol_pcr_amplicon","PCR amplicons","PCR product amplification copies DNA fragments",frag(8,10)+frag(28,36)+frag(48,62),vb=(130,84),fill=BLUE,accent=CORAL)
bl=lambda pts: poly(pts,fill=F2,sw=2)
ring_=lambda x: circ(x,17,9,fill=N,stroke=O,sw=8.4)+circ(x,17,9,fill=N,stroke=A,sw=5)
s=ladder(8,57,78,92,5,w=4,sw=1.6)+ladder(73,122,78,92,5,w=4,sw=1.6)
s+=ring_(44)+ring_(86)+bl([(48,27),(55,24),(78,68),(74,72)])+bl([(82,27),(75,24),(52,68),(56,72)])+circ(65,47.5,2.6,fill=O,stroke=None)
add("mol_crispr_scissors","CRISPR cut (scissors on DNA)","genome editing double strand break DSB knockout nuclease cut",s,vb=(130,102),fill=BLUE,accent=CORAL,detail=YELLOW,fill2=STEEL)
s=path("M16,24 V86 A24,9 0 0 0 64,86 V24Z")+"".join(line(19+9.4*i,31,24+9.4*i,90 if 0<i<4 else 87,O,2,stroke_opacity=.45) for i in range(5))
s+=ell(40,24,24,9,fill=A)+circ(40,24,3.6,fill=D,stroke=None)[:0]
s+=line(40,9,40,3,D,3)+line(24,11,20,5.5,D,3)+line(56,11,60,5.5,D,3)
s=g(s,"translate(0 4)")
add("mol_gfp","Fluorescent protein (GFP)","GFP beta barrel reporter fluorescence mCherry tag",s,vb=(80,106),fill="#7BC96F",accent="#C5EBB5",detail="#F2C14E")
add("mol_fluorophore","Fluorophore","fluorescent dye label tag star probe",
    poly(starpts(50,50,43,20,8),sw=2.5)+circ(50,50,10,fill=A,sw=2.2),fill="#F2C14E",accent=CREAM)
ab=stroke("M50,19 V10 M50,11 L44.5,4.5 M50,11 L55.5,4.5",D,3)
add("mol_bead","Magnetic bead","bead immunoprecipitation pulldown dynabead capture microsphere",
    ring(8,ab)+circ(50,50,31)+path("M50,81 A31,31 0 0 0 78,37 A34,34 0 0 1 28,72 A31,31 0 0 0 50,81Z",fill=O,stroke=None,fill_opacity=.25)+stroke(arc(50,50,22,200,250),A,4),fill="#B08968",accent=CREAM,detail=CORAL)
add("mol_nanoparticle","Nanoparticle","gold nanoparticle AuNP colloid functionalized particle",
    ring(12,line(50,22,50,10,O,2)+circ(50,8.5,3.6,fill=A,sw=1.5))+circ(50,50,27)+stroke(arc(50,50,18.5,200,250),F2,4),fill=GOLD,accent=CORAL,fill2=CREAM)
o,f=tubes(["M8,29 H122"],4.5,F,1.7)
add("mol_oligo","Oligonucleotide","ssDNA oligo probe ASO antisense single strand aptamer",
    "".join(line(14+9.2*i,27,14+9.2*i,10,(A,D)[i%2],3.4) for i in range(12))+o+f,vb=(130,40),fill=BLUE,accent=CORAL,detail=YELLOW)
core=[(42,40,F),(66,40,A),(42,62,A),(66,62,F)]
s=stroke("M30,30 q-8,-6 -6,-14 t-6,-10",O,2.2)+stroke("M78,30 q8,-6 6,-14 t6,-10",O,2.2)+stroke("M54,26 q-4,-8 2,-14",O,2.2)
s+="".join(circ(x,y,15,fill=c,sw=2.2) for x,y,c in core)
dn=["M4,34 C14,36 18,40 22,46 C34,62 74,62 86,46 C92,38 98,34 104,36","M10,62 C16,62 20,60 22,62 C34,80 74,80 86,62"]
o,f=tubes(dn,3.8,D,1.6)
add("mol_histone_octamer","Histone octamer with DNA","nucleosome core particle histone H3 H4 H2A H2B chromatin",g(s+o+f,"translate(6 2)"),vb=(120,86),fill=LILAC,accent=VIOLET,detail=CORAL)
L.save()
