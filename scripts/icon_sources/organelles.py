from lib import *
L=Lib("Organelles & cell structures",20,"organelles.json"); add=L.add
ORANGE="#F2A65A"; LORANGE="#FBD9A8"; DV="#5B5BA8"
# nucleus
pore=rect(47.5,5.5,5,9,rx=2,fill=O,stroke=None)
add("organelle_nucleus","Nucleus","nuclear envelope nucleolus chromatin DNA",
    circ(50,50,42)+circ(50,50,35.5,fill=A,sw=2)+ring(10,pore,start=18)
    +circ(58,57,11,fill=D,sw=2)+stroke("M26,44 q6,-8 12,-2 t10,-6",O,2,stroke_opacity=.4)+stroke("M32,66 q6,6 12,0",O,2,stroke_opacity=.4)+stroke("M58,30 q6,4 12,0",O,2,stroke_opacity=.4),
    fill="#C9CFF2",accent=BLUE,detail=DV)
s=path("M4,36 H28 Q42,36 42,50 Q42,64 28,64 H4")+path("M96,36 H72 Q58,36 58,50 Q58,64 72,64 H96")
s+="".join(line(a,b,c,d,D,2.6) for a,b,c,d in [(39,38,31,20),(45,38,43,18),(55,38,57,18),(61,38,69,20)])
s+="".join(line(a,b,c,d,D,2.6) for a,b,c,d in [(40,62,44,84),(60,62,56,84)])+ell(50,85,8,3.5,fill=N,stroke=D,sw=2.6)
s+=rect(36,38,10,24,rx=5,fill=A,sw=2.2)+rect(54,38,10,24,rx=5,fill=A,sw=2.2)
add("organelle_nuclear_pore","Nuclear pore complex","NPC nucleoporin transport import export envelope",s,fill="#C9CFF2",accent=CORAL,detail=DV)
# mitochondrion
s=rect(6,12,118,56,rx=28)+rect(13,19,104,42,rx=21,fill=A,sw=2)
for x in (36,60,84): s+=rect(x-3.5,15,7,29,rx=3.5,sw=2)+rect(x-2.5,14.5,5,6.5,stroke=None)
for x in (48,72,96): s+=rect(x-3.5,36,7,29,rx=3.5,sw=2)+rect(x-2.5,59,5,6.5,stroke=None)
add("organelle_mitochondrion","Mitochondrion","mitochondria powerhouse ATP cristae respiration OXPHOS",s,vb=(130,80),fill=ORANGE,accent=LORANGE)
# ER
rs=[24,44,64,84]; o,f=tubes([arc(12,98,r,-84,-6) for r in rs],8,sw=2.2)
rb=""
for r in rs:
    k=int(r*1.36/9)
    for i in range(k+1): rb+=circ(*pol(12,98,r+8.3,-82+74*i/max(k,1)),2.4,fill=D,stroke=None)
add("organelle_rough_er","Rough endoplasmic reticulum","RER ER ribosomes secretory translation cisternae",o+f+rb,vb=(110,106),fill="#A9CCE3",detail=DV)
def bz(p,t): 
    return tuple((1-t)**3*p[0][i]+3*t*(1-t)**2*p[1][i]+3*t*t*(1-t)*p[2][i]+t**3*p[3][i] for i in (0,1))
rows=[[(12,24),(30,10),(44,36),(60,24),(76,12),(84,14),(90,28)],[(10,52),(28,40),(44,62),(60,50),(76,38),(82,42),(90,56)],[(12,80),(30,68),(46,90),(62,78),(78,66),(82,72),(90,84)]]
ds=["M%s C%s"%(P(*r[0]),P(*[v for p in r[1:] for v in p])) for r in rows]
def con(r1,s1,t1,r2,s2,t2,bend):
    a=bz(rows[r1][s1*3:s1*3+4],t1); b=bz(rows[r2][s2*3:s2*3+4],t2); my=(a[1]+b[1])/2
    return "M%s C%s"%(P(*a),P(a[0]+bend,my,b[0]-bend,my,*b))
ds+=[con(0,0,.55,1,0,.5,-7),con(1,1,.1,2,1,.1,7),con(0,1,.6,1,1,.7,6)]
o,f=tubes(ds,7.5,sw=2.2)
add("organelle_smooth_er","Smooth endoplasmic reticulum","SER ER tubular network lipid synthesis calcium",o+f,fill="#A9CCE3")
ds=["M%s,%s Q55,%s %s,%s"%(55-h,y,y+13,55+h,y) for y,h in [(16,40),(30,36),(44,31),(58,26),(72,20)]]
o,f=tubes(ds,8,sw=2.2)
add("organelle_golgi","Golgi apparatus","golgi stack cisternae secretory trafficking glycosylation",
    o+f+"".join(circ(x,y,r,fill=A,sw=2) for x,y,r in [(10,30,4.5),(101,27,5),(97,50,4),(16,54,5),(88,72,4.5),(55,93,4.5),(28,78,4)]),vb=(110,102),fill=YELLOW,accent=CORAL)
add("organelle_lysosome","Lysosome","degradation acidic hydrolase lytic vesicle",
    circ(50,50,40)+circ(50,50,33,fill=A,sw=1.8)+dots([(38,38),(60,34),(66,56),(44,64),(52,48)],3.6,fill=D)
    +stroke("M30,52 q4,-5 8,0",O,2.2)+stroke("M54,66 q5,4 9,-1",O,2.2)+stroke("M46,28 q4,3 7,-1",O,2.2),fill=CORAL,accent="#F7C6B6",detail=DV)
o,f=tubes(["M66,36 Q82,28 88,10"],8)
mo,mf=mcircs([(46,56,32)])
add("organelle_endosome","Endosome","early late endocytosis sorting MVB multivesicular",
    o+mo+f+mf+"".join(circ(x,y,r,fill=A,sw=1.8) for x,y,r in [(36,50,7),(54,62,8),(52,42,5.5),(38,70,5)]),fill=SKY,accent=CORAL)
add("organelle_peroxisome","Peroxisome","catalase oxidation microbody",
    circ(50,50,39)+poly(regpts(50,50,17,6,start=15),fill=D,sw=2.2),fill="#B9DDB0",detail=GREEN)
mito=rot(rect(30,40,34,18,rx=9,fill=D,sw=1.8)+stroke("M37,49 l4,-5 l4,10 l4,-10 l4,10 l4,-5",O,1.6),-25,47,49)
add("organelle_autophagosome","Autophagosome","autophagy double membrane LC3 mitophagy cargo",
    circ(50,50,42)+circ(50,50,35,fill=A,sw=2)+mito+dots([(66,62),(58,72),(36,68)],3.2,fill=O,fill_opacity=.45)+circ(66,34,4.5,fill=F,sw=1.6),fill="#9AD0C2",accent=CREAM,detail=ORANGE)
o,f=tubes([arc(46,50,34,50,310)],9)
add("organelle_phagophore","Phagophore","autophagy isolation membrane nascent autophagosome",
    o+f+rot(rect(34,42,26,15,rx=7.5,fill=D,sw=1.8),-20,47,50)+dots([(78,44),(84,60),(64,62)],3.2,fill=O,fill_opacity=.45),fill="#9AD0C2",detail=ORANGE)
add("organelle_ribosome","Ribosome","translation 80S 70S subunit protein synthesis mRNA",
    path("M17,48 C17,24 33,9 52,9 C72,9 85,24 85,46 C85,55 80,58 72,56 Q50,51 28,56 C20,58 17,55 17,48Z")
    +stroke(wave(5,63,95,2.5,4.5),D,3.5)
    +ell(50,77,31,12.5,fill=A),fill=SKY,accent=BLUE,detail=CORAL)
cap=lambda t: g(path("M20,34 V27 Q20,10 35,10 Q50,10 50,27 V34Z",fill=D,sw=2.2),t)
add("organelle_proteasome","Proteasome","26S 20S degradation ubiquitin protein turnover",
    cap("")+cap("translate(0 110) scale(1 -1)")
    +rect(15,32,40,12,rx=6,sw=2.2)+rect(15,43.5,40,12,rx=6,fill=A,sw=2.2)+rect(15,54.5,40,12,rx=6,fill=A,sw=2.2)+rect(15,66,40,12,rx=6,sw=2.2),vb=(70,110),fill=SKY,accent=BLUE,detail=TEAL)
c1=rect(20,16,24,44,rx=5,sw=2.2)+"".join(line(x,21,x,55,O,1.6,stroke_opacity=.6) for x in (26,32,38))
c2=rect(44,58,44,24,rx=5,sw=2.2)+"".join(line(49,y,83,y,O,1.6,stroke_opacity=.6) for y in (64,70,76))
add("organelle_centrosome","Centrosome","centriole MTOC microtubule organizing centre pericentriolar",
    blob(52,50,40,k=9,jit=.08,seed=2,fill=A,stroke=None,fill_opacity=.45)+rot(c1+c2,-12,52,50),fill=TEAL,accent=YELLOW)
s=""
for j in range(3):
    for i in range(11):
        s+=circ(13+10.6*i+3*j,14.5+12.5*j,6.6,fill=(F if i%2==0 else A),sw=1.7)
add("organelle_microtubule","Microtubule","tubulin cytoskeleton alpha beta protofilament",s,vb=(138,54),fill=TEAL,accent="#CFE8DC")
bd=[]
for i in range(12):
    ph=i*math.pi/3.5
    bd.append((math.cos(ph),circ(14+9.6*i,24+6*math.sin(ph),7.6,fill=F,sw=1.7)))
    bd.append((-math.cos(ph),circ(18.8+9.6*i,24-6*math.sin(ph),7.6,fill=A,sw=1.7)))
add("organelle_actin","Actin filament","F-actin microfilament cytoskeleton stress fibre",
    "".join(b for _,b in sorted(bd,key=lambda t:t[0])),vb=(140,48),fill=CORAL,accent="#F2B5A4")
def w2(ph,amp=6.5,per=4.5):
    pts=[(8+144*i/72, 20+amp*math.sin(2*math.pi*per*i/72+ph)) for i in range(73)]
    return smooth(pts,closed=False)
o1,f1=tubes([w2(0)],5.5,F,sw=2); o2,f2=tubes([w2(math.pi)],5.5,A,sw=2)
add("organelle_intermediate_filament","Intermediate filament","keratin vimentin lamin cytoskeleton rope",
    o1+f1+o2+f2,vb=(160,40),fill=VIOLET,accent=LILAC)
cp="M40,108 C40,80 28,60 34,36 Q37,22 46,12"
o,f=tubes([cp],11,sw=2.5)
add("organelle_cilium","Cilium / flagellum","primary cilium axoneme basal body motile flagella",
    o+rect(6,110,68,24,rx=8,fill=F2)+f+stroke(cp[:26],O,1.5,stroke_opacity=.5)+rect(32,107,16,17,rx=3,fill=D,sw=2),vb=(80,140),fill=SKY,fill2=PEACH,detail=CORAL)
add("organelle_vesicle","Vesicle","transport secretory cargo membrane",
    circ(50,50,39)+circ(50,50,31,fill=A,sw=2)+dots([(40,42),(58,40),(50,56),(38,60),(64,58)],4,fill=D),fill=SKY,accent=CREAM,detail=CORAL)
ev=[(34,38,25),(80,30,15),(77,72,19),(30,82,11)]
s="".join(circ(x,y,r)+circ(x,y,r-5.5,fill=A,sw=1.6) for x,y,r in ev)
s+=stroke("M22,36 q4,-7 8,0 t8,0 t8,0",D,2.6)+dots([(30,48),(42,46)],2.6,fill=D)+dots([(78,28),(84,34)],2.4,fill=D)+stroke("M69,72 q4,-6 8,0 t8,0",D,2.4)+circ(30,82,2.2,fill=D,stroke=None)
add("organelle_exosome","Extracellular vesicles","exosome EV microvesicle secreted cargo miRNA",s,vb=(104,100),fill=LILAC,accent=CREAM,detail=CORAL)
add("organelle_lipid_droplet","Lipid droplet","fat triglyceride storage neutral lipid perilipin",
    ring(18,circ(50,10.5,4.3,fill=A,sw=1.6))+circ(50,50,36)+stroke(arc(50,50,27,195,255),A,3.5,stroke_opacity=.8),fill=YELLOW,accent=CORAL)
s=ell(65,42,58,35)+ell(65,42,50,27.5,fill=A,sw=1.8)
for x,k in [(30,3),(52,5),(76,5),(98,3)]:
    y0=42-k*3
    s+=line(x,42,x+22 if x<98 else x,42,O,1.4,stroke_opacity=.6)
for x,k in [(30,3),(52,5),(76,5),(98,3)]:
    for j in range(k): s+=rect(x-8,42-k*3+j*6+0.4,16,5.2,rx=2.6,fill=D,sw=1.4)
add("organelle_chloroplast","Chloroplast","photosynthesis thylakoid grana plastid stroma",s,vb=(130,84),fill=GREEN,accent="#CFE8B9",detail="#3F8F5B")
add("organelle_vacuole","Vacuole","tonoplast storage plant cell sap turgor",
    blob(50,50,41,k=8,jit=.09,seed=6,ry=37)+blob(50,50,34,k=8,jit=.09,seed=6,ry=30,fill=A,sw=1.8)+stroke(arc(50,50,24,200,250,ry=20),F,3.5),fill="#8FC1E3",accent=LBLUE)
def lipid(x,top,head=F,dy=0):
    if top: return line(x-2,18+dy,x-2,33,O,1.6)+line(x+2,18+dy,x+2,33,O,1.6)+circ(x,13+dy,5.6,fill=head,sw=1.8)
    return line(x-2,52-dy,x-2,37,O,1.6)+line(x+2,52-dy,x+2,37,O,1.6)+circ(x,57-dy,5.6,fill=head,sw=1.8)
add("organelle_membrane","Cell membrane","phospholipid bilayer plasma membrane lipid",
    "".join(lipid(12+12.4*i,t) for i in range(10) for t in (1,0)),vb=(136,70),fill=CORAL)
add("organelle_phospholipid","Phospholipid","lipid amphipathic head tail fatty acid",
    stroke("M21,30 V102",O,4)+stroke("M31,30 V64 L38,76 V102",O,4)+rect(17,26,18,9,rx=3,fill=A,sw=2)+circ(26,18,12),vb=(52,110),fill=CORAL,accent=YELLOW)
s=""
for i in range(11):
    raft=3<=i<=7; x=12+12.4*i
    for t in (1,0): s+=lipid(x,t,A if raft else F,dy=-4 if raft else 0)
s+="".join(rect(12+12.4*i+3.7,y,5,10,rx=2.5,fill=D,sw=1.3) for i,y in [(3,20),(5,20),(4,40),(6,40)])
s+=line(74,4,74,-2,O,2)+path(smooth([(74,-8),(84,-13),(86,-4),(79,0),(69,-1),(64,-7)]),fill=D,sw=1.8)
s=g(s,"translate(0 20)")
add("organelle_lipid_raft","Lipid raft","membrane microdomain cholesterol sphingolipid GPI",s,vb=(148,92),fill=CORAL,accent=GOLD,detail=TEAL)
s=rect(6,8,40,84,rx=9)+rect(54,8,40,84,rx=9)+nucleus(26,66,9,sw=2)+nucleus(74,66,9,sw=2)
for y in (19,28,37): s+=ell(46.3,y,4.6,3.6,fill=D,sw=1.6)+ell(53.7,y,4.6,3.6,fill=D,sw=1.6)
add("organelle_tight_junction","Tight junction","claudin occludin ZO-1 barrier cell-cell adhesion",s,fill=PINK,detail=TEAL)
s=path("M45,4 V22 C28,26 14,38 14,52 C14,65 28,71 55,71 C82,71 96,65 96,52 C96,38 82,26 65,22 V4")
s+="".join(circ(x,y,6,fill=A,sw=1.8)+circ(x,y,1.8,fill=D,stroke=None) for x,y in [(36,42),(55,37),(73,43),(46,56),(65,57),(27,55),(83,56)])
s+=dots([(28,78),(40,76),(50,79),(60,76),(71,79),(82,77)],2.3,fill=D)
s+=path("M10,116 V100 C10,89 24,85 55,85 C86,85 100,89 100,100 V116",fill=F2)
s+="".join(rect(x,81,9,9,rx=2.5,fill=D,sw=1.6) for x in (30,50.5,71))
add("organelle_synapse","Synapse","presynaptic postsynaptic neurotransmitter vesicle cleft bouton",s,vb=(110,120),fill=YELLOW,accent=CREAM,detail=CORAL,fill2=SKY)
o,f=tubes(["M23,13 Q46,55 23,97","M57,13 Q34,55 57,97"],12)
add("organelle_chromosome","Chromosome","metaphase chromatid centromere karyotype X",
    o+f+circ(40,55,6,fill=A,sw=2),vb=(80,110),fill=BLUE,accent=CORAL)
bs=[(30,26),(70,38),(110,26),(150,38)]
s=stroke("M7,44 L16,32",A,3.5)+"".join(line(bs[i][0]+13,bs[i][1]+5,bs[i+1][0]-13,bs[i+1][1]-5,A,3.5) for i in range(3))+stroke("M163,43 L170,50",A,3.5)
for x,y in bs:
    s+=circ(x,y,15)+stroke("M%s,%s Q%s,%s %s,%s"%(x-14,y-5,x,y+3,x+14,y-5),A,3.5)+stroke("M%s,%s Q%s,%s %s,%s"%(x-13,y+6,x,y+13,x+13,y+6),A,3.5)
add("organelle_nucleosome","Chromatin (nucleosomes)","beads on a string histone DNA epigenetic nucleosome",s,vb=(178,64),fill=LILAC,accent=CORAL)
s=ell(70,45,65,40,fill=F,fill_opacity=.4)
for a in (120,150,180,210,240): s+=line(*pol(24,45,5,a),*pol(24,45,15,a),D,1.8)+line(*pol(116,45,5,180-a),*pol(116,45,15,180-a),D,1.8)
ys=[]
for cy in (-9,27,63,99):
    s+=stroke("M24,45 Q70,%s 116,45"%cy,D,1.8); ys.append((45+cy)/2)
s+="".join(rect(66,y-6.5,8,13,rx=4,fill=A,sw=1.6) for y in ys)+circ(24,45,5,fill=D,sw=1.8)+circ(116,45,5,fill=D,sw=1.8)
add("organelle_spindle","Mitotic spindle","mitosis metaphase microtubules kinetochore centrosome division",s,vb=(140,90),fill=PEACH,accent=BLUE,detail=TEAL)
import more_organelles
more_organelles.build(L)
L.save()
