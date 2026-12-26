"""Plants, fungi & environment icons -> backend/analysis_ui/icons/plants.json

Original drawings. Run:  python scripts/icon_sources/plants.py
"""
import sys; sys.dont_write_bytecode = True
from lib import *
L=Lib("Plants, fungi & environment",62,"plants.json"); add=L.add
DG="#4E8F5E"; LG="#A8D5A2"; PALE="#EAF4E4"; BROWN="#B08968"; TAN="#E6CCB2"; DBROWN="#7F5539"; WATER="#8EC5E8"; WHITE="#FFFDF5"; TERRA="#D98B5F"; GREY="#C9CED6"
# ------------------------------------------------------------------ helpers (local to this script)
def dom(x,y,rx,ry,deg=0,fill=F,sw=2.2,**kw):
    s=ell(x,y,rx,ry,fill=fill,sw=sw,**kw)
    return rot(s,deg,x,y) if deg else s
def band(ds,w=7,fill=F,sw=2.2,**kw):
    o,f=tubes(ds,w,fill=fill,sw=sw,**kw); return o+f
def strand(d,col,w=3,sw=1.6,**kw): return stroke(d,O,w+2*sw,**kw)+stroke(d,col,w,**kw)
def head(x,y,deg,hs=4.5,col=O):
    return poly([(x,y),pol(x,y,hs*1.9,deg+180-27),pol(x,y,hs*1.9,deg+180+27)],fill=col,stroke=col,sw=1.2)
def arrow(x1,y1,x2,y2,col=O,sw=2.5,hs=4.5):
    a=math.atan2(y2-y1,x2-x1)
    return line(x1,y1,x2-math.cos(a)*hs*1.2,y2-math.sin(a)*hs*1.2,col,sw)+head(x2,y2,math.degrees(a),hs,col)
def union(sh,fill=F,sw=2.4):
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
def leaf(x,y,L_,w,deg,fill=F,sw=2.2,vein=True):
    """A pointed leaf whose base is at x,y, growing along deg."""
    d="M0,0 Q%s %s Q%s 0,0Z"%(P(L_*.45,-w),P(L_,0),P(L_*.45,w))
    s=path(d,fill=fill,sw=sw)+(line(2,0,L_*.8,0,O,1.3,stroke_opacity=.5) if vein else "")
    return g(s,"translate(%s %s) rotate(%s)"%(n(x),n(y),n(deg)))
def mirror(s,W): return g(s,"translate(%s 0) scale(-1 1)"%n(W))
def sunrays(x,y,r,k=8,l=5,col=O,sw=2.2): return ring(k,line(x,y-r-3,x,y-r-3-l,col,sw),x,y)

# ================================================================== plant cells & tissues
def stoma(open_):
    rx=35 if open_ else 26
    s=ell(50,50,rx,43)+line(50,7,50,93,O,2.4)
    s+=ell(50,50,11,25,fill=A,sw=2.2) if open_ else ""
    for sg in (-1,1):
        for y,k in ((26,.5),(40,.68),(60,.68),(74,.5)): s+=dom(50+sg*rx*k,y,4,5.5,fill=D,sw=1.6)
    return s
add("plant_stoma_open","Stoma (open)","guard cells stomata gas exchange transpiration pore epidermis",stoma(True),fill=LG,accent="#5B6C8F",detail=DG)
add("plant_stoma_closed","Stoma (closed)","guard cells stomata closure drought ABA epidermis",stoma(False),fill=LG,detail=DG)
s=rect(24,6,52,88,rx=15)+rect(36,20,28,60,rx=12,fill=F2,sw=1.8)
s+="".join(dom(x,y,3.6,5.6,fill=D,sw=1.5) for x in (30,70) for y in (22,36,50,64,78))+dom(43,13,5.6,3.6,fill=D,sw=1.5)+dom(57,87,5.6,3.6,fill=D,sw=1.5)+dom(57,13,5.6,3.6,fill=D,sw=1.5)+dom(43,87,5.6,3.6,fill=D,sw=1.5)
add("plant_mesophyll_cell","Mesophyll cell","palisade parenchyma chloroplasts vacuole photosynthetic leaf cell",s,fill=LG,detail=DG,fill2=PALE)
s=rect(22,6,36,108,rx=5)+"".join(line(24,y+9,56,y,A,5.5,stroke_linecap="butt") for y in range(13,100,13))+rect(22,6,36,108,rx=5,fill=N)
add("plant_xylem_vessel","Xylem vessel","tracheary element water transport lignin secondary wall vascular",s,vb=(80,120),fill=LBLUE,accent=BROWN)
s=rect(28,6,32,54,rx=5)+rect(28,60,32,54,rx=5)+rect(28,55,32,10,fill=A,sw=2.2)+dots([(34,60),(41,60),(48,60),(55,60)],1.7,fill=O)
s+=rect(62,18,17,40,rx=7,fill=F2,sw=2.2)+circ(70.5,38,5,fill=D,sw=1.6)+rect(62,66,17,36,rx=7,fill=F2,sw=2.2)+circ(70.5,84,5,fill=D,sw=1.6)
s+=dots([(38,20),(50,30),(40,42),(48,78),(38,90),(50,100)],2.8,fill=D,stroke=O,sw=1.2)
add("plant_phloem_sieve_tube","Phloem sieve tube","sieve element companion cell sugar transport translocation vascular",g(s,"translate(-4 0)"),vb=(100,120),fill=LG,accent=BROWN,detail=GOLD,fill2=PALE)
add("plant_root_hair_cell","Root hair cell","trichoblast epidermis nutrient water uptake tip growth",
    path("M12,16 H42 Q49,16 49,23 V31 H92 Q102,31 102,40 Q102,49 92,49 H49 V57 Q49,64 42,64 H12 Q6,64 6,57 V23 Q6,16 12,16Z")
    +rect(12,23,28,34,rx=9,fill=F2,sw=1.8)+circ(64,40,5.5,fill=D,sw=1.6),vb=(108,80),fill=TAN,detail=BROWN,fill2=CREAM)
add("plant_trichome","Trichome","leaf hair branched trichome epidermis Arabidopsis defence",
    "".join(rect(x,80,28,15,rx=5,fill=F2,sw=2.2) for x in (8,36,64))+poly([(43,83),(46,57),(13,27),(50,46),(50,6),(57,46),(88,24),(58,59),(60,83)],sw=2.4),
    fill=PALE,fill2=LG)
add("plant_pollen_grain","Pollen grain","pollen exine microspore allergen male gametophyte",
    poly(starpts(50,50,45,37,18),sw=2.2)+circ(50,50,31,fill=A,sw=2)+ring(3,dom(50,31,4,9,fill=F2,sw=1.5)),fill=YELLOW,accent=GOLD,fill2=CREAM)
add("plant_pollen_tube","Pollen tube","pollen germination tip growth fertilisation sperm cells",
    g(band(["M40,36 Q62,52 56,76 Q51,96 64,106"],11,fill=F2)+poly(starpts(30,24,21,17,14),sw=2)+circ(30,24,12,fill=A,sw=1.8)
    +dots([(57,70),(55,82)],3,fill=D,stroke=O,sw=1.2)+dom(59,97,3.4,5,-20,fill=D,sw=1.2),"translate(0 1)"),vb=(80,118),fill=YELLOW,accent=GOLD,detail=DBROWN,fill2=CREAM)
s="".join(rect(6+18*i,6,18,11,rx=3.5,fill=F2,sw=2) for i in range(6))+"".join(rect(6+12*i,17,12,31,rx=5,sw=2) for i in range(9))
s+="".join(circ(x,y,r,fill=A,sw=2) for x,y,r in [(16,59,9),(37,62,10),(59,58,9),(81,63,10),(103,59,9),(26,77,8),(48,78,8),(70,79,8),(93,78,8.5)])
s+="".join(rect(x,88,20,11,rx=3.5,fill=F2,sw=2) for x in (6,26,74,94))+dom(53,93.5,7,5.5,fill=D,sw=2)+dom(67,93.5,7,5.5,fill=D,sw=2)
add("plant_leaf_cross_section","Leaf cross-section","epidermis palisade spongy mesophyll stoma cuticle leaf anatomy",s,vb=(120,105),fill="#8CC084",accent=LG,detail=DG,fill2=PALE)
s="".join(line(34,y,16,y+5,O,2) for y in (12,22,32))+"".join(line(66,y,84,y+5,O,2) for y in (17,27,37))
s+=path("M34,6 V82 Q34,112 50,120 Q66,112 66,82 V6Z")+"".join(line(x,8,x,76,O,1.4,stroke_opacity=.4) for x in (42,50,58))
s+="".join(line(a,y,b,y,O,1.4,stroke_opacity=.4) for a,b,ys in ((34,42,(20,40,58)),(42,50,(28,50,68)),(50,58,(16,36,60)),(58,66,(26,46,66))) for y in ys)
s+=line(34,76,66,76,O,1.6,stroke_dasharray="3 3")+dots([(40,82),(47,81),(54,82),(61,81),(43,88),(50,87),(57,88),(46,94),(54,94),(50,100)],2.3,fill=D,stroke=O,sw=1)
s+=path("M35,94 Q37,116 50,124 Q63,116 65,94 Q50,112 35,94Z",fill=A,sw=2.2)
add("plant_root_tip","Root tip","root apical meristem root cap elongation zone differentiation zone root hairs",s,vb=(100,130),fill=CREAM,accent=TAN,detail=BROWN)
pr="M37,92 Q10,74 19,40 Q25,22 43,13 Q32,36 34,58 Q35,76 37,92Z"
add("plant_shoot_apical_meristem","Shoot apical meristem","SAM stem cells CLAVATA WUSCHEL leaf primordia shoot apex",
    path("M30,94 V60 Q30,32 50,32 Q70,32 70,60 V94Z",fill=F2)+dom(50,43,10,7,fill=A,sw=1.8)+path(pr)+mirror(path(pr),100)+dom(34,66,6,9,fill=F2,sw=2)+dom(66,66,6,9,fill=F2,sw=2),
    fill="#8CC084",accent=CORAL,fill2=PALE)
add("plant_flower","Flower (Arabidopsis-like)","four petals crucifer Brassicaceae inflorescence stamen carpel floral organ",
    ring(4,dom(50,28,6.5,13,fill=D,sw=2),start=45)+ring(4,dom(50,23,13,19,sw=2.2))+ring(6,line(50,50,50,37,O,1.8)+dom(50,35,3,4.4,fill=F2,sw=1.5),start=30)+circ(50,50,7.5,fill=A,sw=2),
    fill=WHITE,accent=LG,detail=GREEN,fill2=GOLD)
s=line(30,112,30,134,O,2.6)+line(30,16,30,5,O,2.6)+rect(21,14,18,100,rx=9)+line(30,20,30,108,O,1.5,stroke_opacity=.5)
s+="".join(circ(30+(4.5 if i%2 else -4.5),24+i*9.2,3.2,fill=A,sw=1.2) for i in range(10))
add("plant_silique","Silique","seed pod fruit Arabidopsis Brassicaceae valve replum",rot(s,18,30,70),vb=(76,140),fill="#8CC084",accent=TAN)
L.icons[-1]["svg"]=g(L.icons[-1]["svg"],"translate(8 0)")
add("plant_seed","Seed","dormancy seed coat testa embryo grain",
    rot(ell(50,40,37,25)+stroke("M22,44 Q50,58 80,36",O,1.8,stroke_opacity=.45)+dom(17,43,4,6.5,fill=A,sw=1.6)+stroke("M40,24 q10,-6 22,-3",F2,3.2),-14,50,40),
    vb=(100,80),fill=BROWN,accent=DBROWN,fill2=TAN)
add("plant_germinating_seed","Germinating seed","germination radicle hypocotyl cotyledon imbibition seedling emergence",
    g("".join(line(a,b,c,d,O,1.6) for a,b,c,d in [(60,72,68,74),(58,80,66,84),(54,88,61,93),(52,74,45,77),(49,84,42,86)])
    +band(["M58,48 Q64,74 46,98"],6.5,fill=F2)+band(["M44,34 Q34,12 52,10"],5,fill=A)+leaf(52,10,15,6,25,fill=A,sw=1.8,vein=False)+leaf(52,10,13,5,-40,fill=A,sw=1.8,vein=False)
    +rot(ell(50,44,24,17),-18,50,44)+stroke("M34,44 q14,10 30,-4",O,1.8,stroke_opacity=.45),"translate(0 5)"),
    vb=(100,112),fill=BROWN,accent=GREEN,fill2=CREAM)
roots=["M55,8 V46 Q55,80 50,103","M55,28 Q30,38 14,70","M55,34 Q82,44 96,76","M55,54 Q40,70 30,98","M55,58 Q70,76 78,100"]
add("plant_root_nodules","Root system with nodules","legume roots nitrogen fixation nodulation root architecture",
    band(roots,5.5,fill=F)+dots([(36,40),(22,58),(74,46),(90,64),(42,74),(34,90),(66,74),(55,84)],5.6,fill=A,stroke=O,sw=1.8),
    vb=(110,110),fill=TAN,accent=PINK)
bt=lambda x,y,a: rot(rect(x-4.5,y-2,9,4,rx=2,fill=D,sw=1.2),a,x,y)
add("plant_rhizobium_nodule","Rhizobium nodule","root nodule bacteroids symbiosis nitrogen fixation leghaemoglobin legume",
    band(["M13,22 H97"],15,fill=F)+circ(55,60,33,sw=2.5)+circ(55,62,23,fill=A,sw=2)
    +bt(46,54,20)+bt(60,52,-30)+bt(54,66,60)+bt(66,66,10)+bt(44,70,-20)+bt(58,78,-10),vb=(110,100),fill=TAN,accent=PINK,detail=RED)
s=rect(6,12,108,30,rx=9)+"".join(line(x,13,x,41,O,1.6,stroke_opacity=.5) for x in (24,42,60,78,96))
hy=["M36,42 Q32,62 16,74","M36,42 Q46,66 40,92","M84,42 Q90,62 106,70","M84,42 Q78,62 82,92","M34,60 Q24,84 26,94"]
s+="".join(strand(d,A,2.4,1.2) for d in hy)+dots([(16,74),(40,92),(106,70),(82,92),(26,94)],4,fill=A,stroke=O,sw=1.5)
s+="".join(stroke(d,A,2.2) for d in ["M69,41 V28","M69,34 l-5,-6","M69,34 l5,-6","M69,28 l-4,-7","M69,28 l4,-7","M69,28 v-9"])
add("plant_mycorrhiza","Mycorrhiza","arbuscular mycorrhizal fungi AMF hyphae symbiosis phosphate root",s,vb=(120,100),fill=TAN,accent=VIOLET)
s=band(["M24,28 H96","M24,52 H60","M60,40 H96","M24,64 H96"],4.5,fill=F2,sw=1.8)
for x,ys in ((24,(16,28,40,52,64)),(60,(28,40,52,64,76)),(96,(16,28,40,52,64))): s+="".join(rect(x-15,y-5,30,10,rx=5,sw=2) for y in ys)
add("plant_thylakoid_grana","Thylakoid grana","thylakoid stack granum stroma lamellae photosystem light reactions chloroplast",s,vb=(120,92),fill=GREEN,fill2=LG)
add("plant_photosynthesis","Photosynthesis","light reaction carbon fixation CO2 O2 sunlight leaf gas exchange",
    sunrays(24,24,11)+circ(24,24,11,fill=A,sw=2.2)+path("M34,88 Q32,48 88,40 Q92,86 48,94 Q40,94 34,88Z")+stroke("M40,88 Q60,66 84,46",O,1.8,stroke_opacity=.5)
    +line(8,66,22,66,O,2)+circ(15,66,5,fill=D,sw=1.6)+circ(6.5,66,3.8,fill=F2,sw=1.4)+circ(23.5,66,3.8,fill=F2,sw=1.4)+arrow(27,72,38,78,hs=3.6)
    +arrow(86,34,96,24,hs=3.6)+circ(101,13,5,fill=F2,sw=1.6)+circ(109,13,5,fill=F2,sw=1.6),
    vb=(120,100),fill=GREEN,accent=GOLD,detail=SLATE,fill2=SKY)
s=band(["M35,134 V58"],3,fill=D,sw=1.8)
for i in range(6):
    y=104-i*13.5
    s+=line(27,y-8,17,y-28,O,1.6)+line(43,y-13,53,y-33,O,1.6)+dom(28,y,6,10,-26)+dom(42,y-5,6,10,26)
s+=line(35,14,35,4,O,1.6)+dom(35,22,6,10.5)
add("plant_wheat_ear","Wheat ear","wheat spike cereal grain barley crop Triticum awn",s,vb=(70,140),fill=GOLD,detail=GREEN)
cal=lambda x,y: poly(starpts(x,y,6.5,2.6,5),fill=D,sw=1.3)
add("plant_tomato","Tomato plant","Solanum lycopersicum fruit crop Solanaceae",
    "".join(line(a,b,c,d,O,2) for a,b,c,d in [(50,70,64,78),(50,84,40,90)])+band(["M50,116 V22"],4,fill=D,sw=2)
    +leaf(50,44,26,9,-155)+leaf(50,34,26,9,-25)+leaf(50,66,24,8,-200)+leaf(50,58,24,8,15)+leaf(50,24,18,7,-90)
    +circ(67,89,12.5,fill=A,sw=2.3)+cal(67,78)+circ(37,100,10.5,fill=A,sw=2.3)+cal(37,91),
    vb=(100,123),fill=GREEN,accent=RED,detail=DG)
eye=lambda x,y: stroke("M%s q4,-4 8,0"%P(x,y),O,1.8)+circ(x+4,y+2.5,1.5,fill=O,stroke=None)
add("plant_potato_tuber","Potato tuber","Solanum tuberosum tuber storage organ starch crop",
    blob(55,40,40,k=9,jit=.09,seed=11,ry=27)+eye(28,36)+eye(52,24)+eye(70,48)+eye(42,54)+eye(84,32)+stroke("M24,26 q6,-8 16,-9",F2,3.2),
    vb=(110,80),fill="#D9B88A",fill2=CREAM)
add("plant_soybean_pod","Soybean pod","Glycine max legume pod seeds pulse crop",
    line(13,34,5,26,O,2.6)+path("M10,36 Q14,18 32,20 Q44,14 58,18 Q74,14 88,22 Q102,26 108,40 Q98,54 84,54 Q70,58 58,54 Q44,58 30,52 Q14,52 10,36Z")
    +circ(32,36,9,fill=F2,sw=1.8)+circ(58,36,10,fill=F2,sw=1.8)+circ(84,38,9,fill=F2,sw=1.8),vb=(114,70),fill="#8CC084",fill2=YELLOW)
def shoot(x,y0,y1,k):
    s=line(x,y0,x,y1,O,2.2)
    for i in range(k):
        y=y0-(y0-y1)*(i+.6)/k
        s+=leaf(x,y,9,3.4,-150 if i%2 else -30,fill=F,sw=1.5,vein=False)
    return s
add("plant_moss","Moss","bryophyte Physcomitrium gametophyte sporophyte capsule seta",
    line(50,44,50,18,D,2.4)+dom(51,12,5,8,12,fill=A,sw=1.8)+shoot(28,96,56,5)+shoot(50,96,44,6)+shoot(72,96,60,5)+path("M10,104 Q50,82 90,104Z",fill=D,sw=2.3),
    vb=(100,110),fill=GREEN,accent=TERRA,detail=BROWN)
s=stroke("M50,120 Q47,62 54,10",O,2.6)
for i in range(9):
    y=106-i*10.8; ln=30-i*2.8; x=49.5+i*.45
    s+=leaf(x,y,ln,5.2-i*.3,-160,sw=1.6,vein=False)+leaf(x,y,ln,5.2-i*.3,-20,sw=1.6,vein=False)
add("plant_fern_frond","Fern frond","fern pteridophyte pinnae Ceratopteris frond leaf",s+leaf(54,12,9,3,-80,sw=1.6,vein=False),vb=(100,124),fill=GREEN)
add("plant_chlamydomonas","Chlamydomonas","green alga algae flagella chloroplast pyrenoid eyespot unicellular",
    stroke("M44,44 Q28,24 38,5",O,2.4)+stroke("M56,44 Q72,24 62,5",O,2.4)+ell(50,78,30,38)
    +path("M25,70 Q22,112 50,112 Q78,112 75,70 Q70,94 50,94 Q30,94 25,70Z",fill=D,sw=2)+circ(50,103,5.5,fill=O,stroke=None,fill_opacity=.3)
    +circ(50,70,10,fill=A,sw=2)+circ(71,64,3.6,fill=F2,sw=1.3),vb=(100,120),fill=LG,accent=LBLUE,detail=GREEN,fill2=RED)
s=path("M5,32 Q65,-4 125,32 Q65,68 5,32Z")+path("M22,32 Q65,10 108,32 Q65,54 22,32Z",fill=A,sw=1.8)+line(16,32,114,32,O,1.8)
s+="".join(line(x,32-h,x,32-h+5,O,1.3,stroke_opacity=.6)+line(x,32+h,x,32+h-5,O,1.3,stroke_opacity=.6) for x,h in [(30,11),(40,14),(50,16),(60,17),(70,17),(80,16),(90,14),(100,11)])
add("plant_diatom","Diatom","diatom frustule silica pennate phytoplankton Phaeodactylum raphe",s,vb=(130,64),fill=CREAM,accent=GOLD)
s=""
for i in range(10):
    x=12+13*i; y=24+3.5*math.sin(i*.9)
    s+=circ(x,y,9.5,fill=A,sw=3) if i==5 else circ(x,y,7.6,sw=2.2)
add("plant_cyanobacteria_filament","Cyanobacteria filament","Anabaena Nostoc heterocyst blue-green algae nitrogen fixation filamentous",s,vb=(141,48),fill="#7CC5B8",accent=YELLOW)
add("plant_mushroom","Mushroom","fruiting body basidiomycete fungus cap gills stipe",
    path("M40,52 Q42,80 36,100 Q50,108 64,100 Q58,80 60,52Z",fill=F2,sw=2.4)+path("M12,54 Q50,42 88,54 Q50,68 12,54Z",fill=D,sw=2.2)
    +"".join(line(50+d*.5,48,50+d,59-abs(d)*.12,O,1.2,stroke_opacity=.5) for d in (-30,-20,-10,0,10,20,30))
    +path("M7,54 Q9,12 50,10 Q91,12 93,54 Q50,42 7,54Z",fill=A,sw=2.5)+dots([(30,30),(52,22),(70,34),(42,40)],4.2,fill=F2,stroke=O,sw=1.4)+ell(50,74,12.5,4,fill=F2,sw=2),
    vb=(100,112),accent=RED,detail=TAN,fill2=CREAM)
s=band(["M50,118 V76","M50,80 L34,60","M50,80 V56","M50,80 L66,60"],5,fill=F,sw=2)
for x0,y0,a in ((34,60,-104),(50,56,-90),(66,60,-76)):
    for da in (-13,13):
        tip=pol(x0,y0,13,a+da); s+=line(x0,y0,tip[0],tip[1],O,5.4)+line(x0,y0,tip[0],tip[1],F,1.8)
        s+="".join(circ(*pol(tip[0],tip[1],3.5+7.6*j,a+da*1.4),3.7,fill=A,sw=1.4) for j in range(4))
add("plant_penicillium","Mould (Penicillium)","mold conidiophore conidia spores brush fungus Aspergillus",g(s,"translate(0 -9)"),vb=(100,118),fill=LBLUE,accent="#7CC5B8")
add("plant_lichen","Lichen","lichen symbiosis thallus apothecia foliose bioindicator",
    path(smooth(starpts(50,50,45,34,9,jit=.08,seed=4)))+path(smooth(starpts(50,50,31,23,9,start=-70,jit=.1,seed=6)),fill=F2,sw=1.8)
    +"".join(circ(x,y,r,fill=A,sw=1.8)+circ(x,y,r*.45,fill=O,stroke=None,fill_opacity=.3) for x,y,r in [(42,44,6.5),(60,52,7.5),(48,64,5.5),(62,34,5),(30,60,4.5)]),
    fill="#B7C9A8",accent="#F2A65A",fill2="#D5E0C5")
# ================================================================== environment
s=rect(14,22,62,22,stroke=None)+rect(14,44,62,30,fill=A,stroke=None)+rect(14,74,62,40,fill=F2,stroke=None)
s+=line(14,44,76,44,O,1.8)+line(14,74,76,74,O,1.8)+dots([(26,86),(48,82),(64,94),(36,102),(58,106)],4.6,fill=A,stroke=O,sw=1.5)
s+="".join(stroke("M%s,22 q1,8 -2,14"%n(x),O,1.3,stroke_opacity=.6) for x in (26,45,62))+rect(14,22,62,92,rx=3,fill=N,sw=2.5)
s+="".join(leaf(x,22,13,2.8,a,fill=D,sw=1.5,vein=False) for x in (22,34,46,58,70) for a in (-112,-70))
add("env_soil_profile","Soil profile","soil horizons topsoil subsoil rhizosphere pedology core",s,vb=(90,120),fill=DBROWN,accent=BROWN,detail=GREEN,fill2=TAN)
add("env_watering_can","Watering / irrigation","watering can irrigation drought treatment water supply",
    g(band(["M88,44 Q112,50 88,82"],4.5,fill=F,sw=2.2)+band(["M48,66 L22,38"],7,fill=F)+rot(rect(9,29,18,9,rx=3,sw=2.2),-45,18,33.5)
    +path("M42,38 H90 L86,90 H46Z")+line(42,38,90,38,O,2.5)+drop(9,56,3.6)+drop(19,64,3.6)+drop(8,74,3.6)+drop(20,84,3.6),"translate(1 -18)"),
    vb=(110,80),fill=TEAL,accent=WATER)
add("env_rain_cloud","Rain cloud","rain precipitation weather watering humidity",
    union([("c",36,38,17),("c",60,30,22),("c",83,42,15),("r",21,36,76,21,10.5)])+drop(34,72,4)+drop(55,78,4)+drop(76,72,4)+drop(44,90,4)+drop(66,92,4),
    vb=(110,102),fill=GREY,accent=WATER)
def therm(top):
    s=rect(40,6,18,66,rx=9)+circ(49,82,14.5)+circ(49,82,10,fill=A,stroke=None)+rect(45.3,top,7.4,82-top,rx=3.7,fill=A,stroke=None)
    return s+"".join(line(62,y,68,y,O,2) for y in (18,30,42,54))
add("env_thermometer_hot","Thermometer (hot)","heat stress high temperature warming heat shock",
    g(therm(16)+sunrays(84,26,8,l=4)+circ(84,26,8,fill=D,sw=2),"translate(-15 0)"),vb=(104,102),fill=CREAM,accent=RED,detail=GOLD)
add("env_thermometer_cold","Thermometer (cold)","cold stress low temperature chilling freezing vernalisation",
    g(therm(56)+ring(3,line(84,12,84,40,D,2.8)+stroke("M80,15 l4,4 l4,-4 M80,37 l4,-4 l4,4",D,2.2),84,26),"translate(-14 0)"),vb=(104,102),fill=CREAM,accent=BLUE,detail=SKY)
add("env_co2","CO₂","carbon dioxide greenhouse gas elevated CO2 emissions carbon",
    union([("c",30,54,18),("c",52,36,24),("c",80,46,19),("r",16,48,84,26,13)])+line(36,49,74,49,O,2)+line(36,55,74,55,O,2)
    +circ(55,52,9.5,fill=A,sw=2)+circ(36,52,7.5,fill=D,sw=2)+circ(74,52,7.5,fill=D,sw=2),vb=(112,88),fill=GREY,accent=SLATE,detail=CORAL)
sprout=lambda x,y,sc=1: line(x,y,x,y-9*sc,O,2)+leaf(x,y-9*sc,9*sc,3.6*sc,-145,fill=D,sw=1.5,vein=False)+leaf(x,y-9*sc,9*sc,3.6*sc,-35,fill=D,sw=1.5,vein=False)
add("env_growth_chamber","Growth chamber","plant growth cabinet controlled environment phytotron incubator light",
    rect(22,104,10,7,rx=2,fill=O,sw=1.5)+rect(68,104,10,7,rx=2,fill=O,sw=1.5)+rect(12,6,76,100,rx=7)+rect(20,24,60,72,rx=4,fill=F2,sw=2.2)
    +rect(26,29,48,6,rx=3,fill=A,sw=1.8)+"".join(line(x,39,x,43,A,2) for x in (32,41,50,59,68))+line(20,66,80,66,O,2.2)
    +sprout(32,66)+sprout(50,66)+sprout(68,66)+sprout(32,96)+sprout(50,96)+sprout(68,96)+circ(22,15,3,fill=A,sw=1.4)+line(60,15,78,15,O,2),
    vb=(100,114),fill=LBLUE,accent=GOLD,detail=GREEN,fill2=CREAM)
add("env_greenhouse","Greenhouse","glasshouse controlled environment horticulture protected cultivation",
    poly([(10,92),(10,46),(60,10),(110,46),(110,92)])+"".join(line(x,y,x,92,O,1.8) for x,y in [(30,32),(90,32)])+line(10,46,110,46,O,1.8)+line(60,10,60,46,O,1.8)
    +rect(49,58,22,34,rx=2,fill=F2,sw=2.2)+circ(66,76,1.6,fill=O,stroke=None)+sprout(20,90,1.5)+sprout(40,90,1.3)+sprout(81,90,1.3)+sprout(100,90,1.5)+line(6,92,114,92,O,2.6),
    vb=(120,100),fill=LBLUE,detail=GREEN,fill2=CREAM)
s=rect(8,8,84,84,rx=11)+rect(15,15,70,70,rx=6,fill=F2,sw=1.8)
for x,ln in ((25,40),(37.5,52),(50,34),(62.5,56),(75,46)):
    s+=stroke("M%s,31 q2.5,%s 0,%s t0,%s"%(n(x),n(ln/4.0),n(ln/2.0),n(ln/2.0)),O,1.5)+leaf(x,31,7,3,-150,fill=D,sw=1.3,vein=False)+leaf(x,31,7,3,-30,fill=D,sw=1.3,vein=False)
add("env_plate_seedlings","Agar plate with seedlings","vertical plate root growth assay Arabidopsis seedlings square Petri dish phenotyping",s,fill=LBLUE,detail=GREEN,fill2=CREAM)
add("env_pot_plant","Potted plant","pot plant soil cultivation greenhouse experiment",
    band(["M50,66 V30"],3.6,fill=F,sw=2)+leaf(50,56,25,9,-160)+leaf(50,50,25,9,-20)+leaf(50,38,20,8,-135)+leaf(50,36,20,8,-45)+leaf(50,30,17,7,-90)
    +poly([(29,72),(71,72),(65,110),(35,110)],fill=A,sw=2.4)+rect(24,63,52,12,rx=3.5,fill=A,sw=2.4),vb=(100,116),fill=GREEN,accent=TERRA)
s=""
for j in range(3):
    for i in range(3):
        x=8+33*i; y=7+30*j
        s+=rect(x,y,29,26,rx=3.5,fill=(F,A,D)[(i+j)%3],sw=2.2)+"".join(line(x+5,y+6.5+6.5*k,x+24,y+6.5+6.5*k,O,1.3,stroke_opacity=.4) for k in range(3))
add("env_field_plot","Field plots","field trial randomised block design plots agronomy experiment",s,vb=(111,100),fill=GREEN,accent=YELLOW,detail=LG)
ap="M50,18 C61,18 65,29 64,38 C78,48 80,70 68,83 C60,91 40,91 32,83 C20,70 22,48 36,38 C35,29 39,18 50,18Z"
add("env_aphid","Aphid","aphid sap-sucking insect pest Myzus phloem feeder vector",
    "".join(stroke(d,O,2.2)+mirror(stroke(d,O,2.2),100) for d in ["M36,42 L16,34 L10,40","M30,56 L10,56 L6,64","M32,72 L14,82 L12,90","M44,20 Q30,4 14,12","M42,84 L36,96"])
    +path(ap)+stroke("M30,58 Q50,64 70,58",O,1.5,stroke_opacity=.4)+stroke("M32,70 Q50,76 68,70",O,1.5,stroke_opacity=.4)+dots([(43,27),(57,27)],2.6,fill=A,stroke=O,sw=1),
    fill="#A9D18E",accent=RED)
s=""
xs=[16+14.5*i for i in range(7)]
for i,x in enumerate(xs):
    y=48-9*math.sin(i*1.05)
    s+=line(x-3,y+10,x-4,y+17,O,2)+line(x+3,y+10,x+4,y+17,O,2)
for i,x in enumerate(xs):
    y=48-9*math.sin(i*1.05); s+=circ(x,y,11.5,sw=2.3)+circ(x,y-3,2,fill=D,stroke=None)
s+=stroke("M116,30 q2,-10 8,-12 M112,29 q-2,-10 3,-14",O,1.8)+circ(115,42,11.5,fill=A,sw=2.3)+circ(119,39,2,fill=O,stroke=None)+stroke("M113,47 q4,3 8,0",O,1.5)
add("env_caterpillar","Caterpillar","larva lepidoptera herbivore chewing insect pest Spodoptera",s,vb=(132,78),fill="#A9D18E",accent=GOLD,detail=DG)
uw="M53,42 Q34,4 12,14 Q2,34 22,48 Q40,52 53,46Z"; lw="M53,48 Q30,50 22,64 Q24,84 44,76 Q53,64 53,52Z"
wing=path(lw,fill=F2,sw=2.3)+path(uw,sw=2.3)+circ(24,28,5,fill=A,sw=1.6)+circ(34,64,4,fill=A,sw=1.5)
add("env_butterfly","Butterfly (pollinator)","pollinator lepidoptera pollination insect butterfly moth",
    wing+mirror(wing,110)+stroke("M53,30 Q46,16 40,14 M57,30 Q64,16 70,14",O,1.8)+rect(51,27,8,44,rx=4,fill=D,sw=2),vb=(110,90),fill="#F2A65A",accent=CREAM,detail=SLATE,fill2=YELLOW)
o,f=tubes(["M40,14 Q44,60 54,100"],15,fill=F,sw=2.3); mo,mf=mcircs([(45,56,15)],fill=F,sw=2.3)
add("env_nematode_root","Nematode on root","root-knot nematode Meloidogyne gall cyst plant parasite soil",
    g(o+mo+f+mf+stroke("M41,20 Q43,50 48,90",O,1.4,stroke_opacity=.35)+strand("M52,58 Q70,44 76,62 Q82,84 98,76",A,4.4,1.6)+circ(52,58,1.6,fill=O,stroke=None),"translate(-10 0)"),
    vb=(110,114),fill=TAN,accent=PINK)
wp=[(10,56),(28,18),(50,42)]; cl=smooth([qpt(*wp,t) for t in (.62,.72,.82,.9)],closed=False)
worm="M10,56 Q28,18 50,42 Q70,64 88,38 Q96,26 110,32"
add("env_earthworm","Earthworm","Lumbricus annelid soil fauna decomposer bioturbation",
    band([worm],11,fill=F)+stroke(cl,O,15.5,stroke_linecap="butt")+stroke(cl,A,11,stroke_linecap="butt")
    +"".join(line(a,b,c,d,O,1.3,stroke_opacity=.5) for a,b,c,d in [(11,46,19,50),(17,36,25,41),(57,44,51,52),(66,49,63,58),(76,47,79,56),(85,38,91,45),(95,30,99,39)]),
    vb=(120,78),fill=PINK,accent=CORAL)
s=rect(14,10,82,88,rx=11)+path("M17,30 q9.5,-5 19,0 t19,0 t19,0 t19,0 V86 Q93,95 84,95 H26 Q17,95 17,86Z",fill=A,stroke=None)+path("M17,82 Q55,74 93,82 V86 Q93,95 84,95 H26 Q17,95 17,86Z",fill=D,stroke=None)
s+="".join(strand(d,F2,2.6,1.2) for d in ["M36,80 q-6,-12 0,-22 t2,-18","M48,79 q6,-10 0,-20 t-2,-14","M74,80 q-5,-10 0,-18 t2,-12"])
s+=dom(66,48,5,3.4,fill=F2,sw=1.3)+dom(80,40,3.6,2.6,fill=F2,sw=1.2)+circ(26,60,2.4,fill=O,stroke=None,fill_opacity=.5)+circ(60,66,2,fill=O,stroke=None,fill_opacity=.5)
s+=stroke("M17,30 q9.5,-5 19,0 t19,0 t19,0 t19,0",O,1.6)+rect(14,10,82,88,rx=11,fill=N)
add("env_pond_microcosm","Aquatic microcosm","pond mesocosm aquarium freshwater ecosystem experiment tank",s,vb=(110,106),fill=PALE,accent=WATER,detail=BROWN,fill2=GREEN)
cb=["M55,98 V60","M55,78 Q36,68 30,40","M55,72 Q74,62 80,36","M55,62 Q52,38 44,16","M55,62 Q60,40 68,18","M34,56 Q22,52 16,38","M76,52 Q88,48 96,34"]
add("env_coral","Coral","coral reef cnidarian Acropora symbiosis bleaching marine",
    ell(55,100,38,8,fill=D,sw=2.3)+band(cb,8.5,fill=F)+dots([(30,40),(80,36),(44,16),(68,18),(16,38),(96,34),(55,84),(42,60),(68,56)],2,fill=F2),
    vb=(112,112),fill=CORAL,detail=GREY,fill2=CREAM)
s=circ(30,34,21)+circ(30,34,13,fill=F2,sw=1.6)+ring(8,line(30,14.5,30,20,O,1.4),30,34)+circ(30,34,3,fill=O,stroke=None,fill_opacity=.5)
s+=stroke("M80,14 V6 M66,54 L58,64 M92,54 L100,64",O,2.2)+poly([(80,13),(96,28),(92,52),(80,60),(66,52),(64,28)],fill=A,sw=2.3)+stroke("M64,36 Q80,44 96,36",O,1.6)
s+="".join(line(x,84,x+(-5 if i%2 else 5),72,O,1.3)+line(x,84,x+(5 if i%2 else -5),96,O,1.3) for i,x in enumerate((22,38,54,70,86)))+"".join(circ(x,84,7,fill=D,sw=2) for x in (22,38,54,70,86))
add("env_phytoplankton","Phytoplankton","diatom dinoflagellate microalgae primary producers plankton bloom",s,vb=(110,104),fill=YELLOW,accent=TERRA,detail=GREEN,fill2=CREAM)
ant="M50,24 Q28,18 8,38"
s=stroke(ant,O,2.4)+mirror(stroke(ant,O,2.4),120)+"".join(line(a,b,c,d,O,1.4)+mirror(line(a,b,c,d,O,1.4),120) for a,b,c,d in [(34,22,31,14),(22,27,17,20),(14,33,8,29),(46,48,34,54),(46,58,36,66)])
s+=line(58,88,50,100,O,2.2)+line(62,88,70,100,O,2.2)+rect(56,68,8,22,rx=3.5,sw=2.2)
s+=path("M60,10 C76,10 80,34 76,52 C74,62 68,71 60,73 C52,71 46,62 44,52 C40,34 44,10 60,10Z")+dom(60,46,5,15,fill=D,sw=1.6)+circ(60,21,3.6,fill=A,sw=1.4)
add("env_copepod","Copepod (zooplankton)","zooplankton crustacean Calanus grazer plankton marine",s,vb=(120,106),fill=LBLUE,accent=RED,detail="#F2A65A")
nodes=[(20,88,F),(55,88,F),(90,88,F),(37,52,A),(73,52,A),(55,16,D)]
def link(a,b):
    (x1,y1,_),(x2,y2,_)=nodes[a],nodes[b]; an=math.atan2(y2-y1,x2-x1); r=13
    return arrow(x1+math.cos(an)*r,y1+math.sin(an)*r,x2-math.cos(an)*r,y2-math.sin(an)*r,hs=3.6,sw=2.2)
add("env_food_web","Food web","trophic levels food chain producers consumers predator ecology network",
    "".join(link(a,b) for a,b in [(0,3),(1,3),(1,4),(2,4),(3,5),(4,5)])+"".join(circ(x,y,10.5,fill=c,sw=2.3) for x,y,c in nodes),
    vb=(110,104),fill=GREEN,accent=YELLOW,detail=CORAL)
add("env_globe","Globe","earth world global climate biogeography planet",
    circ(50,50,42)+path("M26,24 Q40,16 50,24 Q48,34 40,38 Q44,48 36,56 Q38,70 30,74 Q20,60 22,46 Q14,36 26,24Z",fill=A,sw=1.8)
    +path("M62,36 Q76,30 84,42 Q88,56 78,64 Q72,78 62,72 Q64,60 56,52 Q54,42 62,36Z",fill=A,sw=1.8)+dom(58,20,7,3.6,fill=A,sw=1.6)+circ(50,50,42,fill=N),
    fill=WATER,accent=GREEN)
add("env_map_pin","Sampling site","map pin location field site GPS sampling point",
    ell(50,100,17,4.5,fill=O,stroke=None,fill_opacity=.25)+path("M50,99 C50,99 19,62 19,40 C19,22 33,9 50,9 C67,9 81,22 81,40 C81,62 50,99 50,99Z",fill=A,sw=2.6)+circ(50,40,13,fill=F2,sw=2.3),
    vb=(100,108),accent=CORAL,fill2=CREAM)
L.save()
