from lib import *
L=Lib("Microbes & viruses",40,"microbes.json"); add=L.add
DV="#5B5BA8"; LTEAL="#BFE3D6"
def rod(cx,cy,ln,w,ang=0,fill=F,sw=2.5): return rot(rect(cx-ln/2,cy-w/2,ln,w,rx=w/2,fill=fill,sw=sw),ang,cx,cy)
def wv(x0,y0,ln,amp=4,per=2.5,ang=0):
    pts=[(x0+ln*i/(per*8), y0+amp*math.sin(2*math.pi*i/8)) for i in range(int(per*8)+1)]
    a=math.radians(ang); pts=[(x0+(x-x0)*math.cos(a)-(y-y0)*math.sin(a), y0+(x-x0)*math.sin(a)+(y-y0)*math.cos(a)) for x,y in pts]
    return smooth(pts,closed=False)
nuc="M30,40 q6,-12 12,0 t12,0 q6,10 12,-2 t12,2 q-4,10 -12,4 t-14,2 q-8,6 -12,-2"
add("microbe_bacillus","Rod bacterium (bacillus)","bacteria bacterium rod bacilli prokaryote",
    rot(rect(10,22,100,36,rx=18)+stroke("M32,40 q6,-10 12,0 t12,0 t12,0 t12,0 t10,0",A,3)+dots([(26,32),(90,48),(44,50),(74,30)],2,fill=O,fill_opacity=.4),-14,60,40),vb=(120,80),fill=TEAL,accent="#4E8A72")
add("microbe_bacillus_flagella","Flagellated bacterium","bacteria flagella motile rod salmonella pseudomonas",
    stroke(wv(88,42,56,5,2.5,-16),O,2.2)+stroke(wv(90,42,56,5,2.5,0),O,2.2)+stroke(wv(88,42,56,5,2.5,16),O,2.2)
    +rect(8,25,86,34,rx=17)+stroke("M26,42 q6,-10 12,0 t12,0 t12,0 t12,0",A,3),vb=(152,84),fill=TEAL,accent="#4E8A72")
cocc=lambda x,y,r,sw=2.5: circ(x,y,r,fill=D,sw=sw)+circ(x,y,r*.74,fill=F,sw=sw*.7)
add("microbe_coccus","Coccus","bacteria spherical cocci round bacterium",
    cocc(50,50,39)+stroke(arc(50,50,20,200,250),D,3.5),fill=LILAC,detail=VIOLET)
add("microbe_diplococcus","Diplococcus","bacteria pair cocci neisseria pneumococcus",
    "".join(ell(x,38,26,29,fill=D)+ell(x,38,18.5,21.5,fill=F,sw=1.8) for x in (35,85)),vb=(120,76),fill=LILAC,detail=VIOLET)
add("microbe_streptococcus","Streptococcus (chain)","bacteria cocci chain strep gram positive",
    "".join(cocc(18+22.8*i,35+8*math.sin(i*1.15),12.4,2.2) for i in range(6)),vb=(150,70),fill=LILAC,detail=VIOLET)
add("microbe_staphylococcus","Staphylococcus (cluster)","bacteria cocci cluster grape staph aureus MRSA gram positive",
    "".join(cocc(x,y,12.4,2.2) for x,y in [(38,20),(62,20),(26,41),(50,41),(74,41),(38,62),(62,62),(50,83)]),fill=YELLOW,detail=GOLD)
o,f=tubes([wave(9,25,141,9,5)],6,F,2.2)
add("microbe_spirochete","Spirochete","bacteria spiral corkscrew borrelia treponema leptospira",o+f,vb=(150,50),fill=CORAL)
o,f=tubes([wave(34,30,116,9,2)],12,F,2.5)
add("microbe_spirillum","Spirillum","bacteria spiral helical campylobacter helicobacter flagella",
    stroke(wv(30,30,-24,4,1.5,18),O,2)+stroke(wv(30,30,-24,4,1.5,-18),O,2)+stroke(wv(120,30,24,4,1.5,18),O,2)+stroke(wv(120,30,24,4,1.5,-18),O,2)+o+f,vb=(150,60),fill=CORAL)
o,f=tubes(["M52,56 Q62,22 100,26"],22,F,2.5)
add("microbe_vibrio","Vibrio","bacteria comma curved rod cholera flagellum",
    stroke("M48,64 q-10,10 -16,0 t-14,4 t-10,8",O,2.4)+o+f+stroke("M57,52 Q66,32 92,30",O,2,stroke_opacity=.35),vb=(120,90),fill=TEAL)
s=stroke(wv(100,48,46,5,2,-14),O,2.2)+stroke(wv(100,48,46,5,2,14),O,2.2)
for x in range(34,90,8): s+=line(x,31,x-2,20,O,1.8)+line(x,65,x-2,76,O,1.8)
for a in (120,150,180,210,240): s+=line(*pol(32,48,16,a),*pol(32,48,27,a),O,1.8)
for a in (-60,60): s+=line(*pol(86,48,16,a),*pol(86,48,27,a),O,1.8)
s+=rect(14,30,90,36,rx=18)+stroke("M32,48 q6,-10 12,0 t12,0 t12,0 t12,0",A,3)
add("microbe_ecoli","E. coli","Escherichia coli bacteria pili fimbriae flagella gram negative rod",s,vb=(152,96),fill=TEAL,accent="#4E8A72")
s=rect(6,76,128,10,rx=4,fill=F2,sw=2.2)+path("M12,76 C8,52 28,36 50,38 C58,16 92,14 100,34 C120,34 134,54 128,76Z",fill=A,sw=2.2)
s+=rod(40,60,24,10,-20,sw=1.8)+rod(74,34,24,10,15,sw=1.8)+rod(98,58,24,10,-35,sw=1.8)+rod(66,64,24,10,5,sw=1.8)
s+="".join(circ(x,y,5.5,fill=D,sw=1.8) for x,y in [(52,48),(88,44),(28,66),(112,66),(64,48),(86,68)])
add("microbe_biofilm","Bacterial biofilm","biofilm matrix EPS community surface attached bacteria",g(s,"translate(0 -8)"),vb=(140,86),fill=TEAL,accent=LTEAL,detail=VIOLET,fill2="#C9D1DC")
# viruses
s=pline([(38,104),(18,90),(8,126)],O,2.5)+pline([(62,104),(82,90),(92,126)],O,2.5)+pline([(43,106),(33,113),(31,128)],O,2.5)+pline([(57,106),(67,113),(69,128)],O,2.5)
s+=rect(44,60,12,42,rx=2,fill=A,sw=2.2)+"".join(line(44,y,56,y,O,1.6) for y in range(68,100,6))
s+=poly([(50,6),(73,19),(73,46),(50,59),(27,46),(27,19)])+pline([(27,19),(50,31),(73,19)],O,1.8,stroke_opacity=.45)+line(50,31,50,59,O,1.8,stroke_opacity=.45)
s+=rect(41,57,18,6,rx=2,fill=D,sw=2)+rect(35,100,30,7,rx=2.5,fill=D,sw=2)
add("virus_bacteriophage","Bacteriophage","phage T4 virus bacteria tail fibre capsid",s,vb=(100,134),fill=SKY,accent=LBLUE,detail=DV)
spk=path("M48.2,20 L45.5,9.5 Q50,3.5 54.5,9.5 L51.8,20Z",fill=A,sw=1.8)
add("virus_coronavirus","Coronavirus","enveloped virus spike SARS-CoV-2 COVID corona virion",
    ring(12,spk)+circ(50,50,32)+stroke("M34,46 q5,-9 10,0 t10,0 t10,0",O,2.2,stroke_opacity=.45)+stroke("M38,60 q5,-9 10,0 t10,0",O,2.2,stroke_opacity=.45)
    +dots([(32,34),(68,36),(70,64),(30,62),(50,74),(50,27)],2.4,fill=D),fill=LPINK,accent=RED,detail=GOLD)
def icosa(cx,cy,r,ri,op=.45):
    hx=regpts(cx,cy,r,6); tr=[pol(cx,cy,ri,a) for a in (90,210,330)]
    s=poly(hx)+poly(tr,fill=N,sw=1.8,stroke_opacity=op)
    for a,t in zip((90,210,330),tr):
        for b in (a-60,a,a+60): s+=line(*t,*pol(cx,cy,r,b),O,1.8,stroke_opacity=op)
    return s
fib=line(50,20,50,8,O,2.4)+circ(50,7,3.8,fill=A,sw=1.6)
add("virus_adenovirus","Adenovirus","icosahedral non-enveloped virus capsid fibre vector AdV",
    fit(ring(6,fib)+icosa(50,50,31,14),.95),fill=SKY,accent=CORAL)
ha=rect(48,7.5,4,13,rx=2,fill=A,sw=1.5); na=line(50,20,50,11,O,1.8)+rect(45.5,6.5,9,5.5,rx=2.5,fill=D,sw=1.5)
s=ring(8,ha)+ring(8,na,start=22.5)+circ(50,50,31)
s+=ring(7,circ(50,35,5,fill=O,stroke=None,fill_opacity=.45))+circ(50,50,5,fill=O,stroke=None,fill_opacity=.45)
add("virus_influenza","Influenza virus","flu enveloped virus hemagglutinin neuraminidase HA NA segmented",s,fill=LBLUE,accent=BLUE,detail=CORAL)
gp=line(50,17,50,9,O,2.2)+circ(50,7.5,4.2,fill=D,sw=1.6)
cone="M36,36 Q50,24 64,36 L56,68 Q50,75 44,68Z"
add("virus_hiv","HIV virion","retrovirus HIV lentivirus cone capsid gp120 enveloped",
    ring(9,gp)+circ(50,50,34)+circ(50,50,28.5,fill=N,sw=1.6,stroke_opacity=.35)+path(cone,fill=A,sw=2.2)
    +stroke("M45,40 q4,5 0,10 t0,10",O,1.8)+stroke("M54,40 q4,5 0,10 t0,10",O,1.8),fill=LPINK,accent=VIOLET,detail=RED)
s=icosa(50,50,40,18)
add("virus_aav","AAV particle","adeno-associated virus vector gene therapy capsid AAV9",s,fill="#F2B880")
vsvg=line(50,17,50,11,O,2)+path("M45,11 Q45,5 50,5 Q55,5 55,11Z",fill=D,sw=1.5)
add("virus_lentivirus","Lentiviral vector","lentivirus LV transduction vector VSV-G gene delivery",
    ring(12,vsvg)+circ(50,50,34)+path(cone,fill=A,sw=2.2)+stroke("M46,38 V60",O,1.8)+stroke("M54,38 V60",O,1.8)
    +rect(43.5,44,5,9,rx=1.5,fill=F2,sw=1.3)+rect(51.5,44,5,9,rx=1.5,fill=F2,sw=1.3),fill=LBLUE,accent=SKY,detail=TEAL,fill2=CORAL)
# fungi / eukaryotic microbes
o,f=mcircs([(42,57,29,31),(75,29,14)])
add("microbe_yeast","Budding yeast","yeast Saccharomyces cerevisiae fungus bud",
    o+f+circ(52,42,9.5,fill=F2,sw=1.8)+nucleus(38,64,11,sw=2)+ell(22,40,3,5,fill=N,sw=1.6,stroke_opacity=.5,transform="rotate(35 22 40)"),fill=YELLOW,fill2=CREAM)
ds=["M10,98 Q44,92 64,68 T120,26","M64,68 Q88,76 120,72","M36,91 Q28,64 44,42"]
o,f=tubes(ds,9,F,2.3)
sep="".join(rot(line(x,y-6,x,y+6,O,2),a,x,y) for x,y,a in [(26,95,-8),(52,81,-42),(78,55,-40),(100,40,-36),(88,72,8),(32,70,80)])
add("microbe_hyphae","Fungal hyphae","fungus mycelium mold filamentous hypha conidia aspergillus",
    o+f+sep+"".join(circ(x,y,5.5,fill=A,sw=1.8) for x,y in [(47,31),(38,25),(52,20),(42,14),(57,30)]),vb=(130,110),fill=LTEAL,accent=TEAL)
add("microbe_spore","Spore","endospore bacterial spore dormant resistant fungal",
    rot(ell(50,50,42,31)+ell(50,50,33,22.5,fill=A,sw=2)+ell(50,50,23,13.5,fill=D,sw=2),-30),fill=YELLOW,accent=CREAM,detail=GOLD)
add("microbe_plasmodium_rbc","Plasmodium-infected red blood cell","malaria parasite ring stage infected erythrocyte iRBC",
    circ(50,50,41)+circ(50,50,24,fill=O,stroke=None,fill_opacity=.12)+circ(45,50,13,fill=N,stroke=O,sw=9.4)+circ(45,50,13,fill=N,stroke=A,sw=5.4)+circ(56,40.5,5.5,fill=D,sw=1.8)
    +dots([(70,60),(66,68)],2.2,fill=O,fill_opacity=.6),fill=RED,accent=LILAC,detail=DV)
am=[(20,30),(36,20),(48,32),(60,12),(78,18),(76,40),(92,50),(88,68),(70,64),(64,86),(46,88),(42,70),(24,76),(9,62),(22,48),(11,38)]
add("microbe_amoeba","Amoeba","protozoan protist pseudopod amoeboid entamoeba dictyostelium",
    path(smooth(am,t=1.1))+nucleus(54,48,10,sw=2)+circ(34,56,6.5,fill=F2,sw=1.8)+dots([(66,30),(72,54),(52,72),(30,36)],3,fill=D,stroke=O,sw=1.3),fill=LBLUE,detail=TEAL,fill2=CREAM)
add("microbe_archaeon","Archaeon","archaea extremophile S-layer methanogen sulfolobus",
    g(stroke(wv(74,36,22,3,1.5,-35),O,2)+stroke(wv(80,48,18,3,1.5,-5),O,2)+stroke(wv(76,62,20,3,1.5,30),O,2)
    +blob(44,50,35,k=7,jit=.14,seed=8,fill=D)+blob(44,50,27.5,k=7,jit=.14,seed=8,sw=1.8,stroke_dasharray="4 3")
    +stroke("M30,48 q6,-10 12,0 t12,0",O,2.4,stroke_opacity=.45),"translate(-2 2)"),fill=YELLOW,detail=CORAL)
rg=lambda x,y: circ(x,y,6,fill=N,stroke=O,sw=6.2)+circ(x,y,6,fill=N,stroke=D,sw=3)
add("microbe_bacterium_plasmid","Bacterium with plasmids","bacteria plasmid transformation chromosome nucleoid cloning host",
    rect(8,16,114,52,rx=26)+stroke("M24,42 q5,-14 11,0 q5,14 10,0 q5,-14 11,0 q5,14 10,0 q5,-12 10,-2",A,3.2)+rg(92,32)+rg(102,52)+rg(84,54),vb=(130,84),fill=TEAL,accent="#4E8A72",detail=CORAL)
o,f=tubes([wave(66,20,112,5,2)],5,D,1.8)
s=rod(28,24,36,14,-25,sw=2)+rod(92,48,38,14,20,sw=2)+rod(34,82,34,13,10,sw=2)+o+f
s+="".join(circ(x,y,7,fill=A,sw=2) for x,y in [(50,50),(62,58),(48,64)])+"".join(circ(x,y,5.5,fill=F2,sw=1.8) for x,y in [(14,54),(24,60),(82,78),(93,80),(104,78)])
s+=stroke(wv(60,86,-10,3,1,0),O,1.8)[:0]+circ(74,36,4.5,fill=F2,sw=1.8)
add("microbe_microbiome","Microbiome mix","gut microbiota community flora commensal bacteria mixed",s,vb=(120,100),fill=TEAL,accent=VIOLET,detail=CORAL,fill2=YELLOW)
import more_microbes
more_microbes.build(L)
L.save()
