from lib import *
L=Lib("Cells",10,"cells.json"); add=L.add
SW=2.5
# --- generic
add("cell_animal","Animal cell","eukaryote eukaryotic generic mammalian cytoplasm nucleus",
    blob(50,50,41,k=9,jit=0.07,seed=3,ry=37)+nucleus(45,50,15)
    +rot(ell(72,36,8,4.2,fill=D,sw=1.8),35,72,36)+rot(ell(70,66,8,4.2,fill=D,sw=1.8),-30,70,66)+rot(ell(30,74,7,4,fill=D,sw=1.8),20,30,74)
    +circ(27,30,3.5,fill=O,stroke=None,fill_opacity=.25)+circ(55,24,2.5,fill=O,stroke=None,fill_opacity=.25))
add("cell_round","Round cell","generic simple cell suspension lymphocyte circle",
    circ(50,50,40)+nucleus(50,50,20))
add("cell_plant","Plant cell","cell wall vacuole chloroplast leaf mesophyll",
    rect(8,10,84,80,rx=11,fill=D)+rect(15,17,70,66,rx=6,fill=F,sw=2)
    +path("M44,26 H72 Q78,26 78,32 V68 Q78,75 71,75 H52 Q44,75 44,66 Z",fill=A,sw=2)
    +circ(29,64,9,fill=F2,sw=2)+circ(31,66,3,fill=O,stroke=None,fill_opacity=.35)
    +ell(29,29,7.5,4.2,fill=D,sw=1.8)+ell(28,44,7.5,4.2,fill=D,sw=1.8)+ell(30,78,0.1,0.1,fill=D,sw=1.8)[:0]
    ,fill=LGREEN,accent=LBLUE,detail=GREEN,fill2=VIOLET)
# --- epithelia
mv="".join(rect(x-2,5,4,14,rx=2,sw=1.8) for x in (21,28,35,42,49))
add("cell_epithelial_columnar","Columnar epithelial cell","epithelium enterocyte microvilli brush border intestine",
    mv+rect(14,14,42,90,rx=7)+nucleus(35,82,12,ry=14),vb=(70,110),fill=PINK)
add("cell_epithelial_cuboidal","Cuboidal epithelial cell","epithelium cube kidney tubule duct",
    rect(13,13,74,74,rx=11)+nucleus(50,50,18),fill=PINK)
add("cell_epithelial_squamous","Squamous epithelial cell","epithelium flat thin alveolar endothelium",
    path("M6,30 C32,27 44,11 65,11 C86,11 98,27 124,30 C98,36 88,41 65,41 C42,41 32,36 6,30Z")+nucleus(65,26,15,ry=8),vb=(130,52),fill=PINK)
cil="".join(stroke("M%s,16 q%s,-5 0,-10"%(x, 3 if i%2 else -3),O,1.8) for i,x in enumerate(range(12,70,5)))
add("cell_epithelial_ciliated","Ciliated epithelial cell","cilia airway bronchial multiciliated epithelium",
    "".join(stroke("M%s,20 C%s,14 %s,10 %s,5"%(x,x-3,x+4,x+2),O,2) for x in (19,25,31,37,43,49))
    +rect(14,18,42,86,rx=7)+nucleus(35,80,12,ry=14)
    +"".join(circ(x,24,1.6,fill=O,stroke=None) for x in (19,25,31,37,43,49)),vb=(70,110),fill=PINK)
s=rect(6,72,138,9,rx=4.5,fill=D,sw=2)
for i in range(5):
    x=10+26*i
    s+=rect(x,14,26,58,rx=5)+nucleus(x+13,52,8,ry=10,sw=2)
add("cell_epithelial_sheet","Epithelial sheet","epithelium monolayer barrier tissue basement membrane layer",s,vb=(150,90),fill=PINK,detail=TEAL)
add("cell_goblet","Goblet cell","mucus mucin secretory intestine airway",
    path("M30,104 C29,86 34,76 26,62 C12,40 17,10 40,10 C63,10 68,40 54,62 C46,76 51,86 50,104 Z")
    +nucleus(40,91,7.5,ry=6.5,sw=2)
    +dots([(31,27),(46,24),(39,38),(27,42),(51,40),(40,52)],6,fill=D,stroke=O,sw=1.8),vb=(80,112),fill=PINK,detail=TEAL)
add("cell_keratinocyte","Keratinocyte","skin epidermis prickle spinous desmosome",
    ring(16,line(50,8,50,16,O,2.2))+poly(regpts(50,50,35,8,start=22.5),sw=SW)+nucleus(50,50,14),fill=YELLOW)
# --- connective / muscle
add("cell_fibroblast","Fibroblast","stroma connective tissue mesenchymal spindle CAF",
    path(smooth([(5,24),(38,28),(62,19),(92,21),(120,21),(145,9),(131,31),(145,48),(114,43),(90,52),(62,51),(38,44),(9,61),(25,39)]))
    +nucleus(76,36,14,ry=9),vb=(150,70),fill=YELLOW)
add("cell_smooth_muscle","Smooth muscle cell","spindle vascular SMC contractile",
    path("M6,26 C42,8 98,8 134,26 C98,44 42,44 6,26Z")+nucleus(70,26,17,ry=6),vb=(140,52),fill="#F2A99B")
st="".join(line(x,16,x,44,A,2,stroke_opacity=.55) for x in range(18,146,8))
add("cell_muscle_fiber","Skeletal muscle fibre","myofiber myocyte striated sarcomere myotube",
    rect(6,13,148,34,rx=11)+st+ell(40,18.5,10,3.6,fill=D,sw=1.8)+ell(104,18.5,10,3.6,fill=D,sw=1.8)+ell(72,41.5,10,3.6,fill=D,sw=1.8)+ell(132,41.5,8,3.6,fill=D,sw=1.8)
    +rect(6,13,148,34,rx=11,fill=N),vb=(160,60),fill="#F2A99B",accent=RED,detail=VIOLET)
body=[(10,30),(84,30),(100,12),(130,12),(130,36),(108,36),(101,45),(108,54),(130,54),(130,78),(100,78),(84,60),(10,60)]
st="".join(line(x,34,x,56,A,2,stroke_opacity=.55) for x in range(18,84,8))
st+="".join(line(x,16,x,32,A,2,stroke_opacity=.55) for x in (106,114,122))+"".join(line(x,58,x,74,A,2,stroke_opacity=.55) for x in (106,114,122))
add("cell_cardiomyocyte","Cardiomyocyte","heart cardiac muscle myocyte intercalated disc",
    poly(body,sw=SW)+st+nucleus(50,45,13,fill=D,ry=8.5)+line(10,30,10,60,O,4.5)+line(130,12,130,36,O,4.5)+line(130,54,130,78,O,4.5)
    ,vb=(140,90),fill="#F2A99B",accent=RED,detail=VIOLET)
add("cell_adipocyte","Adipocyte","fat cell lipid droplet adipose white",
    circ(50,50,43)+circ(47,47,34,fill=A,sw=2)+stroke(arc(47,47,26,200,255),F,3.5,stroke_opacity=.8)
    +rot(ell(77,77,9,4,fill=D,sw=1.8),-45,77,77),fill=PEACH,accent=YELLOW,detail=VIOLET)
add("cell_hepatocyte","Hepatocyte","liver cell binucleate parenchyma",
    poly(regpts(50,50,43,6,start=0),sw=SW)+nucleus(37,48,11)+nucleus(63,54,11)
    +dots([(50,26),(30,70),(72,32),(52,74),(74,72),(26,30)],2.2,fill=O,fill_opacity=.3),fill="#E2A28B")
# --- blood
add("cell_rbc","Red blood cell","erythrocyte RBC blood biconcave",
    ell(50,50,43,36)+path("M30,48 C30,38 70,38 70,48 C70,60 30,60 30,48Z",fill=O,stroke=None,fill_opacity=.22)
    +stroke("M33,52 C38,60 62,60 67,52",O,2,stroke_opacity=.5),fill=RED)
add("cell_platelet","Platelet","thrombocyte clot activated coagulation",
    fit(path(smooth(starpts(50,50,44,21,7,jit=.1,seed=5),t=.9))+dots(scatter(50,50,16,6,seed=2,mind=8),2.8,fill=A),.92,dx=1,dy=1),fill=LILAC,accent=VIOLET)
def gran(k,r,seed,avoid,mind,**kw): return dots(scatter(50,50,40,k,seed=seed,mind=mind,avoid=avoid,margin=r+3),r,**kw)
lob=[(33,42),(50,31),(67,43),(58,62)]
add("cell_neutrophil","Neutrophil","granulocyte PMN polymorphonuclear innate immune",
    circ(50,50,41)+gran(14,1.8,4,[(x,y,15) for x,y in lob],7,fill=D)
    +stroke("M33,42 L50,31 L67,43 L58,62",O,3)+"".join(circ(x,y,10.5,fill=A,sw=2.2) for x,y in lob),fill=LPINK,detail=CORAL)
lob=[(36,44),(64,54)]
add("cell_eosinophil","Eosinophil","granulocyte allergy parasite innate immune",
    circ(50,50,41)+gran(16,3.3,7,[(x,y,17) for x,y in lob],8.5,fill=D)
    +stroke("M36,44 L64,54",O,3)+"".join(circ(x,y,12.5,fill=A,sw=2.2) for x,y in lob),fill=LPINK,detail=CORAL)
add("cell_basophil","Basophil","granulocyte histamine allergy innate immune",
    circ(50,50,41)+stroke("M38,46 L62,54",O,3)+circ(38,46,12,fill=A,sw=2.2,fill_opacity=.6)+circ(62,54,12,fill=A,sw=2.2,fill_opacity=.6)
    +gran(17,4.6,11,[],11,fill=D,stroke=O,sw=1.5),fill=LPINK,detail="#5B5BA8")
kid="M28,54 C24,36 42,24 60,28 C76,32 80,48 72,56 C65,62 58,50 51,54 C44,58 47,70 39,70 C32,70 29,62 28,54Z"
add("cell_monocyte","Monocyte","blood mononuclear kidney nucleus innate immune",
    circ(50,50,41)+path(kid,fill=A,sw=2.2),fill=LBLUE)
add("cell_macrophage","Macrophage","phagocyte phagocytosis innate immune TAM kupffer",
    fit(path(smooth(starpts(50,50,46,31,6,start=-70,jit=.08,seed=4),t=1.1))
    +g(path(kid,fill=A,sw=2.2),"translate(18 22) scale(0.55)")
    +circ(64,40,6.5,fill=D,sw=1.8)+circ(64,40,2.4,fill=O,stroke=None)+circ(60,62,5,fill=D,sw=1.8)+circ(42,68,3.5,fill=D,sw=1.8),.92,dx=1,dy=-2),fill="#F2C9A0")
add("cell_dendritic","Dendritic cell","DC antigen presenting APC",
    fit(path(smooth(starpts(50,50,45,20,8,jit=.07,seed=9),t=.9))+path(kid,fill=A,sw=2.2,transform="translate(26.5 26) scale(0.46)"),.92,dx=2,dy=-.5),fill=LILAC)
add("cell_mast","Mast cell","histamine granules degranulation allergy",
    circ(50,50,41)+gran(22,3.6,3,[(50,50,17)],9,fill=D,stroke=O,sw=1.4)+nucleus(50,50,12),fill=LPINK,detail=VIOLET)
tcr=rect(45.6,6,3.6,14,rx=1.8,fill=D,sw=1.5)+rect(50.8,6,3.6,14,rx=1.8,fill=D,sw=1.5)
add("cell_t","T cell","lymphocyte TCR CD4 CD8 adaptive immune T-cell",
    ring(8,tcr)+circ(50,50,33)+nucleus(50,50,23),fill=LBLUE,detail=TEAL)
bcr=stroke("M50,20 V11 M50,12 L44.5,5 M50,12 L55.5,5",D,3.2)
add("cell_b","B cell","lymphocyte BCR antibody adaptive immune B-cell",
    ring(8,bcr)+circ(50,50,33)+nucleus(50,50,23),fill=LBLUE,detail=CORAL)
yy=lambda x,y,a: g(stroke("M0,8 V0 M0,1 L-5,-5 M0,1 L5,-5",D,3),"translate(%s %s) rotate(%s)"%(x,y,a))
add("cell_plasma","Plasma cell","antibody secreting B cell ASC immunoglobulin",
    ell(46,52,38,33)+stroke(arc(36,52,24,-50,50),O,1.8,stroke_opacity=.45)+stroke(arc(36,52,31,-42,42),O,1.8,stroke_opacity=.45)+stroke(arc(36,52,38,-30,30),O,1.8,stroke_opacity=.45)
    +circ(34,52,16,fill=A,sw=2.2)+ring(6,circ(34,41.5,2.8,fill=O,stroke=None,fill_opacity=.4),34,52)+circ(34,52,2.8,fill=O,stroke=None,fill_opacity=.4)
    +yy(97,24,60)+yy(104,50,90)+yy(97,76,120),vb=(116,100),fill=LBLUE,detail=CORAL)
add("cell_nk","NK cell","natural killer lymphocyte cytotoxic granules innate",
    circ(50,50,40)+nucleus(43,47,21)+dots([(70,36),(76,50),(72,64),(62,72),(66,56)],3.4,fill=D,stroke=O,sw=1.4),fill=LBLUE,detail=RED)
ah=lambda a: poly([pol(50,50,36.5,a),pol(50,50,49.5,a),pol(50,50,43,a+13)],fill=D,stroke=D,sw=1)
add("cell_stem","Stem cell","pluripotent iPSC ESC progenitor self-renewal",
    stroke(arc(50,50,43,200,318),D,3.5)+ah(318)+stroke(arc(50,50,43,20,138),D,3.5)+ah(138)
    +circ(50,50,29)+nucleus(50,50,17),fill=YELLOW,detail=TEAL)
# --- states
chro=lambda x,f: "".join(stroke("M%s,%s q%s,%s 0,%s"%(x,y,f*7,5,10),A,4.5) for y in (22,35,48))
add("cell_dividing","Dividing cell","mitosis cytokinesis proliferation division anaphase",
    "".join(mcircs([(38,45,29.5),(82,45,29.5)]))
    +"".join(stroke("M12,45 Q60,%s 108,45"%y,O,1.3,stroke_opacity=.45) for y in (22,38,52,68))
    +chro(40,-1)+chro(80,1)+circ(12,45,2.5,fill=O,stroke=None)+circ(108,45,2.5,fill=O,stroke=None),vb=(120,90),fill=PEACH)
bl=[(26,34,11),(50,22,9),(74,32,12),(80,58,9),(62,78,11),(34,74,10),(20,54,8)]
add("cell_apoptotic","Apoptotic cell","apoptosis cell death blebbing dying caspase",
    "".join(mcircs([(50,50,24)]+[(x,y,r-1) for x,y,r in bl]))
    +dots([(44,44),(57,50),(46,59)],5.5,fill=A,stroke=O,sw=1.8)+dots([(74,32),(34,74)],3,fill=A,stroke=O,sw=1.5)
    +circ(92,40,4.5,sw=2)+circ(12,30,4,sw=2)+circ(86,84,5,sw=2)+circ(14,78,3.5,sw=2),fill="#D8D2C4",accent="#6C6FA8")
add("cell_tumor","Tumour cell","cancer malignant neoplastic transformed tumor",
    blob(50,50,39,k=11,jit=.2,seed=12)+blob(48,50,20,k=7,jit=.2,seed=5,fill=A,sw=2.2)
    +circ(42,46,4,fill=O,stroke=None,fill_opacity=.4)+circ(54,56,3.2,fill=O,stroke=None,fill_opacity=.4),fill="#E8A9C0",accent="#8E6BB8")
s=""; cells=[]
for q in range(-3,4):
    for r_ in range(-3,4):
        x=50+16*(q+r_/2); y=50+16*0.866*r_
        if math.hypot(x-50,y-50)<36: cells.append((x,y))
for x,y in cells: s+=circ(x,y,9.6,sw=2)
for x,y in cells:
    if math.hypot(x-50,y-50)<18: s+=circ(x,y,9.6,fill=O,stroke=None,fill_opacity=.22)
for x,y in cells: s+=circ(x,y,3.4,fill=A,stroke=None)
add("cell_spheroid","Tumour spheroid","cancer cell cluster aggregate 3D culture tumoroid",s,fill="#E8A9C0",accent="#8E6BB8")
lob=[(50,56,29),(27,31,15),(76,30,14),(80,74,11)]
s="".join(mcircs([(x,y,r-1.2) for x,y,r in lob]))
s+="".join(circ(x,y,r-8.6,fill=O,stroke=None) for x,y,r in lob if r>12)+"".join(circ(x,y,r-10.4,fill=F2,stroke=None) for x,y,r in lob if r>12)
for x,y,r in lob:
    k=max(5,int(2*math.pi*(r-4.6)/8.5))
    for i in range(k):
        px,py=pol(x,y,r-(4.6 if r>12 else 5.5),360*i/k+10)
        if all(math.hypot(px-a,py-b)>c-3 for a,b,c in lob if (a,b)!=(x,y)): s+=circ(px,py,2.6,fill=A,stroke=None)
add("cell_organoid","Organoid","3D culture mini organ enteroid crypt lumen budding",s,fill=PINK,fill2=CREAM)
# --- germ / embryo
add("cell_sperm","Sperm","spermatozoon gamete male fertilization flagellum",
    stroke(wave(58,28,154,7,3),O,3)+rect(40,23,22,10,rx=5,fill=D,sw=2.2)
    +path("M44,28 C44,17 34,10 22,11 C11,12 5,21 5,28 C5,35 11,44 22,45 C34,46 44,39 44,28Z")
    +path("M19,11.5 C10,14 5,21 5,28 C5,35 10,42 19,44.5 C14,36 14,20 19,11.5Z",fill=A,sw=2),vb=(160,56),fill=LBLUE,detail=CORAL)
zona=lambda: circ(50,50,39.5,fill=D,stroke=D,sw=7,fill_opacity=.3)+circ(50,50,43,fill=N,sw=2.2)+circ(50,50,36,fill=N,sw=1.6)
add("cell_oocyte","Oocyte","egg ovum gamete female zona pellucida germinal vesicle",
    circ(50,50,43,fill=D,sw=2.5)+circ(48,52,33,sw=2)+nucleus(42,48,12)+circ(77,27,5,sw=1.8),fill=YELLOW,detail="#BFE3D6")
add("cell_embryo_2cell","Two-cell embryo","zygote cleavage blastomere early embryo development",
    zona()+circ(35,50,17)+circ(65,50,17)+nucleus(35,50,6.5,sw=1.8)+nucleus(65,50,6.5,sw=1.8),fill=YELLOW,detail="#BFE3D6")
tb=ring(14,ell(50,19.5,7.6,4.6,sw=1.8)+circ(50,19.5,1.7,fill=O,stroke=None,fill_opacity=.5))
icm="".join(circ(x,y,6.4,fill=A,sw=1.8) for x,y in [(34,62),(44,68),(33,50),(45,57),(54,64) ])
add("cell_blastocyst","Blastocyst","embryo inner cell mass trophoblast trophectoderm ICM blastocoel",
    zona()+tb+icm,fill=YELLOW,detail="#BFE3D6")
# --- vascular / endocrine / bone
add("cell_endothelial","Endothelial cell","vessel lining endothelium vascular HUVEC",
    path("M6,34 C30,32 40,12 65,12 C90,12 100,32 124,34 C124,40 118,42 110,42 H20 C12,42 6,40 6,34Z")+nucleus(65,27,16,ry=8.5),vb=(130,52),fill="#F2A99B")
o,f=tubes([arc(50,50,31,a+5,a+55) for a in range(0,360,60)],7,F,2)
s=circ(50,50,43,fill=D)+circ(50,50,35.5,fill=F2,sw=2)+o+f
s+=ring(6,ell(50,19,5.5,2.5,fill=O,stroke=None,fill_opacity=.6),start=30)
s+="".join(ell(x,y,7.5,6,fill=A,sw=1.8)+ell(x,y,3,2.2,fill=O,stroke=None,fill_opacity=.25) for x,y in [(42,42),(60,50),(44,60)])
add("cell_blood_vessel","Blood vessel cross-section","capillary artery vein endothelium lumen vasculature",s,fill=PINK,accent=RED,detail=CORAL,fill2=CREAM)
gr=[(68,30),(76,48),(70,66),(54,76),(34,74),(58,22),(60,58),(26,38),(42,26)]
add("cell_beta","Beta cell","pancreas islet insulin granules endocrine secretory",
    circ(50,50,41)+nucleus(40,50,14)+"".join(circ(x,y,5.6,fill=F2,sw=1.5)+circ(x,y,2.6,fill=D,stroke=None) for x,y in gr),fill=PEACH,detail="#5B5BA8",fill2=CREAM)
ruf="M108,74 "+" ".join("q-3,10 -6,0 q-3,-8 -6,0" for _ in range(8))
add("cell_osteoclast","Osteoclast","bone resorption multinucleated giant cell ruffled border",
    path("M6,78 H40 Q60,90 82,78 H114 V90 Q114,95 109,95 H11 Q6,95 6,90Z",fill=F2,sw=2.2)
    +path("M12,74 C6,40 30,13 62,13 C92,13 114,40 108,74 "+ruf[7:]+"Z")
    +"".join(nucleus(x,y,8.5,sw=2) for x,y in [(38,44),(60,32),(80,46),(58,54)]),vb=(120,100),fill=PINK,fill2=CREAM)
s=rect(6,70,108,16,rx=4,fill=F2,sw=2.2)+rect(6,64,108,7,rx=3.5,fill=D,sw=2)
for i in range(3): s+=path("M%s,64 V30 A14,14 0 0 1 %s,30 V64Z"%(14+32*i,42+32*i))+nucleus(28+32*i,34,8,sw=2)
add("cell_osteoblast","Osteoblasts","bone formation osteoid matrix deposition",s,vb=(120,92),fill=LBLUE,fill2=CREAM,detail=YELLOW)
# --- nervous
def neuron_parts(d1,d2,w1=5,w2=3.5):
    o1,f1=tubes(d1,w1); o2,f2=tubes(d2,w2); return o1+o2,f1+f2
d1=["M48,50 Q36,36 22,24","M48,50 Q30,54 10,48","M48,50 Q44,70 30,88","M48,50 Q58,32 58,10","M48,50 C80,50 96,60 136,58"]
d2=["M30,31 Q30,20 34,10","M22,24 L10,22","M24,52 Q18,60 12,70","M40,74 Q48,82 54,92","M57,26 Q68,20 76,14","M136,58 L150,46","M136,58 L153,60","M136,58 L149,74"]
o,f=neuron_parts(d1,d2)
soma=smooth([(48,32),(63,45),(62,62),(46,68),(32,58),(34,40)])
add("cell_neuron","Neuron","nerve cell axon dendrite soma brain neural",
    o+mpath(soma)[0]+f+mpath(soma)[1]+circ(48,50,8,fill=A,sw=2)+dots([(150,46),(153,60),(149,74)],3.6,fill=F,stroke=O,sw=2),vb=(160,100),fill="#F2CC8F")
d1=["M34,45 H160"]; d2=["M34,45 L16,22","M34,45 L8,44","M34,45 L18,70","M34,45 L40,14","M34,45 L44,76","M24,32 L12,34 ","M160,45 L172,32","M160,45 L174,48","M160,45 L170,62"]
o,f=neuron_parts(d1,d2,4,3.5)
soma=smooth([(34,28),(50,38),(50,52),(36,62),(20,54),(20,36)])
my="".join(rect(60+23*i,36,19,18,rx=9,fill=D,sw=2.2) for i in range(4))
add("cell_neuron_myelinated","Myelinated neuron","myelin sheath axon node of Ranvier nerve schwann",
    o+mpath(soma)[0]+f+mpath(soma)[1]+circ(35,45,8,fill=A,sw=2)+my+dots([(172,32),(174,48),(170,62)],3.4,fill=F,stroke=O,sw=2),vb=(182,90),fill="#F2CC8F",detail=SKY)
rnd=random.Random(7); d1=[];d2=[]
for i in range(7):
    a=i*360/7+rnd.uniform(-8,8); r=rnd.uniform(39,45); sg=rnd.choice([-1,1])
    m=pol(50,50,r*.55,a+sg*12); e=pol(50,50,r,a)
    d1.append("M50,50 Q%s %s"%(P(*m),P(*e)))
    b=qpt((50,50),m,e,.55); e2=pol(50,50,r*.92,a+sg*24)
    d2.append("M%s L%s"%(P(*b),P(*e2)))
o1,f1=tubes(d1,4.5,sw=2.2); o2,f2=tubes(d2,3,sw=2.2)
add("cell_astrocyte","Astrocyte","glia glial star brain GFAP",
    fit(o1+o2+mcircs([(50,50,11)])[0]+f1+f2+mcircs([(50,50,11)])[1]+circ(50,50,6.5,fill=A,sw=2),.96,dy=-2),fill="#F2B880")
d1=["M50,50 L34,30 L20,26","M50,50 L74,36 L84,20","M50,50 L72,68 L90,70","M50,50 L42,74 L28,90","M50,50 L24,56 L8,50"]
d2=["M34,30 L36,12","M27,28 L14,14","M74,36 L92,40","M79,28 L70,10","M72,68 L78,90","M81,69 L94,56","M42,74 L56,92","M35,82 L18,80","M24,56 L14,68","M16,53 L10,36"]
o1,f1=tubes(d1,3.5,sw=2); o2,f2=tubes(d2,2.4,sw=2)
add("cell_microglia","Microglia","glia ramified brain macrophage immune CNS",
    o1+o2+mcircs([(50,50,10,8)],sw=2)[0]+f1+f2+mcircs([(50,50,10,8)])[1]+ell(50,50,6,4.6,fill=A,sw=1.8),fill="#A9D3C0")
ax=line(6,16,114,16,O,4)+line(6,84,114,84,O,4)
shs=[(12,8,42,16),(66,8,42,16),(12,76,42,16),(66,76,42,16)]
o,f=tubes(["M60,50 Q40,40 33,24","M60,50 Q80,40 87,24","M60,50 Q40,60 33,76","M60,50 Q80,60 87,76"],4)
add("cell_oligodendrocyte","Oligodendrocyte","glia myelin sheath CNS white matter",
    ax+o+mcircs([(60,50,13)])[0]+f+mcircs([(60,50,13)])[1]+circ(60,50,7.5,fill=A,sw=2)+"".join(rect(x,y,w,h,rx=8,fill=D,sw=2.2) for x,y,w,h in shs),vb=(120,100),fill="#F2B880",detail=SKY)
L.save()
