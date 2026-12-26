from common import *
import math
L=Lib("lab_equipment.json","Lab equipment & consumables",50,{"fill":"#DCE6F2","accent":"#5B8DEF","detail":"#F2B872","outline":"#3D405B","fill2":"#FFFFFF"})
I=L.icon
# ---------- pipetting
I("lab_micropipette","Micropipette","pipette pipettor single channel p200 p1000 gilson liquid handling",[
 r(27,9,6,12), r(22,4,16,7,3,A),
 p("M40 22 L50 24 Q55 26 54 34 L50 33 Q50 30 40 30 Z"),
 p("M19 22 Q19 18 23 18 L37 18 Q41 18 41 22 L39 70 Q38 78 34 80 L26 80 Q22 78 21 70 Z"),
 r(25,28,10,14,2,D,w=2),
 p("M27 80 L33 80 L32.5 99 L27.5 99 Z"),
 p("M26.5 98 L33.5 98 L30.9 126 L29.1 126 Z",fo=.6,w=2), p("M28.2 112 L31.8 112 L30.9 126 L29.1 126 Z",A,s=0),
 ],vb=(60,130))
tips=[]
for i in range(8):
    x=14.5+i*10.14
    tips+=[p("M%.1f 86 L%.1f 86 L%.1f 122 L%.1f 122 Z"%(x-3,x+3,x+1,x-1),fo=.6,w=2), p("M%.1f 106 L%.1f 106 L%.1f 122 L%.1f 122 Z"%(x-1.9,x+1.9,x+1,x-1),A,s=0)]
I("lab_multichannel_pipette","Multichannel pipette","pipette 8 channel multi plate liquid handling",[
 r(46,7,8,10), r(41,4.5,18,6,3,A),
 p("M60 20 L68 22 Q72 24 71 31 L67 30 Q67 28 60 28Z"),
 p("M40 17 Q40 13 44 13 L56 13 Q60 13 60 17 L60 56 L40 56 Z"), r(45,22,10,14,2,D,w=2),
 p("M43 56 L57 56 L60 70 L40 70Z"), r(8,70,84,16,4)]+tips,vb=(100,130))
I("lab_pipette_tip","Pipette tip","tip disposable filter tip liquid",[
 p("M17 8 L43 8 L43 24 L39 30 L32.5 100 Q30 104 27.5 100 L21 30 L17 24 Z",fo=.7,s=0),
 p("M24.3 66 L35.7 66 L32.5 100 Q30 104 27.5 100 Z",A,s=0),
 p("M17 8 L43 8 L43 24 L39 30 L32.5 100 Q30 104 27.5 100 L21 30 L17 24 Z",N),
 l(17,16,43,16,w=2), l(21,30,39,30,w=2)],vb=(60,110))
I("lab_serological_pipette","Serological pipette","stripette 10 ml 25 ml pipette cell culture",[
 p("M19 8 L31 8 L31 118 L27 136 L26.5 154 L23.5 154 L23 136 L19 118 Z",fo=.6,s=0),
 r(20.5,11,9,8,2,D,s=0),
 p("M19 62 L31 62 L31 118 L27 136 L26.5 154 L23.5 154 L23 136 L19 118 Z",A,s=0,fo=.85),
 p("M19 8 L31 8 L31 118 L27 136 L26.5 154 L23.5 154 L23 136 L19 118 Z",N,w=2)]+
 [l(19,y,25 if (y//10)%2 else 23,y,w=1.5) for y in range(30,120,10)],vb=(50,160))
# ---------- tubes
MT="M35 32 L65 32 L65 58 L54 89 Q50 95 46 89 L35 58 Z"
ML=p("M35.8 60 L64.2 60 L54 89 Q50 95 46 89 Z",A,s=0)
I("lab_microtube","Microcentrifuge tube (closed)","eppendorf 1.5 ml tube sample closed",[
 p(MT,fo=.7,s=0),ML,p(MT,N), p("M67 30 Q77 30 77 23 Q77 19 67 22",N), r(27,21,8,4,2), r(33,18,34,10,3), r(32,27,36,6,2),
 l(58,40,65,40,w=1.5),l(60,48,65,48,w=1.5)])
I("lab_microtube_open","Microcentrifuge tube (open)","eppendorf 1.5 ml tube sample open lid",[g([
 p(MT,fo=.7,s=0),ML,p(MT,N), p("M68 30 Q78 31 80 26",N), r(71,10,6,16,2), r(77,5,9,26,3), r(32,27,36,6,2),
 l(58,40,65,40,w=1.5),l(60,48,65,48,w=1.5)],t="translate(-6 0)")])
strip=[]
for i in range(8):
    x=16+14*i
    strip+=[p("M%d 20 Q%d 12 %d 12 Q%d 12 %d 20 Z"%(x-5.5,x-5.5,x,x+5.5,x+5.5),w=2)]
strip.append(r(8,20,114,5,2.5,w=2))
for i in range(8):
    x=16+14*i
    d="M%d 25 L%d 25 L%d 36 L%.1f 58 Q%d 61 %.1f 58 L%d 36Z"%(x-5,x+5,x+5,x+1.5,x,x-1.5,x-5)
    strip+=[p(d,fo=.7,s=0),p("M%.1f 46 L%.1f 46 L%.1f 58 Q%d 61 %.1f 58Z"%(x-3.4,x+3.4,x+1.5,x,x-1.5),A,s=0),p(d,N,w=2)]
I("lab_pcr_strip","PCR tube strip","8 strip pcr tubes 0.2 ml",strip,vb=(130,72))
C15="M16 20 L34 20 L34 104 L26.5 132 Q25 135 23.5 132 L16 104 Z"
I("lab_conical_15","15 ml conical tube","falcon tube 15 ml centrifuge tube",[
 p(C15,fo=.7,s=0), p("M16 66 L34 66 L34 104 L26.5 132 Q25 135 23.5 132 L16 104Z",A,s=0), p(C15,N),
 r(13,6,24,14,3,D), l(19,9,19,17,w=1.5),l(25,9,25,17,w=1.5),l(31,9,31,17,w=1.5)]+[l(28 if y%20 else 26,y,34,y,w=1.5) for y in range(34,100,10)],vb=(50,140))
C50="M15 22 L55 22 L55 100 L37.5 131 Q35 135 32.5 131 L15 100Z"
I("lab_conical_50","50 ml conical tube","falcon tube 50 ml centrifuge tube",[
 p(C50,fo=.7,s=0), p("M15 60 L55 60 L55 100 L37.5 131 Q35 135 32.5 131 L15 100Z",A,s=0), p(C50,N),
 r(11,6,48,16,3,D)]+[l(x,9,x,19,w=1.5) for x in (19,27,35,43,51)]+[l(47 if y%20 else 44,y,55,y,w=1.5) for y in range(34,96,10)],vb=(70,140))
CV="M20 30 L40 30 L40 86 Q40 96 30 96 Q20 96 20 86Z"
I("lab_cryovial","Cryovial","cryotube cryo vial freezing stock liquid nitrogen",[
 p(CV,fo=.7,s=0), p("M20 60 L40 60 L40 86 Q40 96 30 96 Q20 96 20 86Z",A,s=0), p(CV,N),
 r(24,42,12,14,1.5,D,w=1.5), r(17,8,26,22,3,A)]+[l(x,12,x,26,w=1.5) for x in (23,30,37)]+[p("M16 100 L44 100 L40 94 L20 94Z",w=2)],vb=(60,110))
TT="M16 13 L16 106 Q16 120 25 120 Q34 120 34 106 L34 13 Z"
I("lab_test_tube","Test tube","glass tube culture tube",[
 p(TT,fo=.7,s=0), p("M16 62 L34 62 L34 106 Q34 120 25 120 Q16 120 16 106Z",A,s=0), p(TT,N), r(13,8,24,6,3),
 c(22,80,2,F,s=0,fo=.7),c(28,96,2.5,F,s=0,fo=.7)],vb=(50,130))
rack=[r(8,36,7,52,0,D),r(105,36,7,52,0,D)]
for x in (26,49,71,94):
    d="M%d 14 L%d 70 Q%d 78 %d 78 Q%d 78 %d 70 L%d 14 Z"%(x-7,x-7,x-7,x,x+7,x+7,x+7)
    rack+=[p(d,fo=.75,s=0),p("M%d 44 L%d 70 Q%d 78 %d 78 Q%d 78 %d 70 L%d 44 Z"%(x-7,x-7,x-7,x,x+7,x+7,x+7),A,s=0),p(d,N),r(x-9,9,18,6,3)]
rack+=[r(6,32,108,9,2,D),r(6,84,108,9,2,D)]
I("lab_tube_rack","Tube rack","rack tubes holder stand",rack,vb=(120,100))
# ---------- glassware
EF="M41 14 L41 38 L17 82 Q13 91 23 91 L77 91 Q87 91 83 82 L59 38 L59 14 Z"
I("lab_erlenmeyer","Erlenmeyer flask","conical flask culture shake flask glassware",[
 p(EF,fo=.7,s=0), p("M27.9 62 L72.1 62 L83 82 Q87 91 77 91 L23 91 Q13 91 17 82Z",A,s=0), p(EF,N), r(37,9,26,6,3),
 c(44,76,2.5,F,s=0,fo=.7),c(56,82,2,F,s=0,fo=.7),c(52,70,1.5,F,s=0,fo=.7)])
BK="M17 11 Q22 11 22 17 L22 80 Q22 90 32 90 L68 90 Q78 90 78 80 L78 17 Q78 11 82 11"
I("lab_beaker","Beaker","glass beaker solution buffer",[
 p("M22 14 L22 80 Q22 90 32 90 L68 90 Q78 90 78 80 L78 14Z",fo=.7,s=0), p("M22 46 L78 46 L78 80 Q78 90 68 90 L32 90 Q22 90 22 80Z",A,s=0), p(BK,N)]+
 [l(68 if i%2 else 64,y,78,y,w=1.5) for i,y in enumerate(range(28,84,11))])
I("lab_round_flask","Round-bottom flask","boiling flask florence chemistry glassware",[
 p("M42 12 L42 36 A30 30 0 1 0 58 36 L58 12 Z",fo=.7,s=0), p("M20 66 A30 30 0 0 0 80 66 Z",A,s=0),
 p("M42 12 L42 36 A30 30 0 1 0 58 36 L58 12 Z",N), r(38,7,24,6,3)])
I("lab_graduated_cylinder","Graduated cylinder","measuring cylinder volume glassware",[
 r(20,14,20,100,0,F,s=0,fo=.7), r(20,58,20,56,0,A,s=0), p("M15 9 Q20 9 20 15 L20 114 L40 114 L40 15 Q40 9 44 9",N), r(9,114,42,8,3)]+
 [l(32 if i%2 else 29,y,40,y,w=1.5) for i,y in enumerate(range(24,110,10))],vb=(60,130))
RB="M18 46 Q18 30 34 28 L46 28 Q62 30 62 46 L62 104 Q62 112 54 112 L26 112 Q18 112 18 104Z"
I("lab_reagent_bottle","Reagent bottle","media bottle schott duran buffer stock solution",[
 p(RB,fo=.7,s=0), p("M18 56 L62 56 L62 104 Q62 112 54 112 L26 112 Q18 112 18 104Z",A,s=0,fo=.7), p(RB,N),
 r(24,66,32,28,2,F2,w=2), l(29,75,51,75,w=1.5), l(29,82,45,82,w=1.5), r(31,19,18,10), r(27,6,26,15,3,D)],vb=(80,120))
WB="M22 52 Q22 40 34 38 L34 32 L52 32 L52 38 Q64 40 64 52 L64 104 Q64 112 56 112 L30 112 Q22 112 22 104Z"
I("lab_wash_bottle","Wash bottle","squeeze bottle ethanol water rinse",[
 p("M43 24 L43 12 Q43 8 48 8 L68 8 L82 22",N,w=3),
 p(WB,fo=.7,s=0), p("M22 66 L64 66 L64 104 Q64 112 56 112 L30 112 Q22 112 22 104Z",A,s=0), l(43,40,43,104,w=1.5,so=.5), p(WB,N), r(31,23,24,10,3,D)],vb=(90,120))
# ---------- culture ware
I("lab_petri_dish","Petri dish with colonies","agar plate colonies bacteria top view culture",[
 c(50,50,43), c(50,50,37,A,fo=.35,w=2)]+[c(x,y,rr,D,w=1.5) for x,y,rr in ((38,40,5),(58,33,3.5),(64,55,6),(44,63,4),(56,72,3),(30,55,2.5),(71,40,2.5),(50,49,2.5),(34,70,2))])
I("lab_petri_dish_side","Petri dish (side view)","agar plate side view dish lid",[
 p("M16 30 L16 46 Q16 50 20 50 L100 50 Q104 50 104 46 L104 30Z",fo=.7,s=0), p("M16 39 L104 39 L104 46 Q104 50 100 50 L20 50 Q16 50 16 46Z",A,s=0),
 p("M36 39 a5 4 0 0 1 10 0Z",D,w=1.5),p("M58 39 a4 3 0 0 1 8 0Z",D,w=1.5),p("M76 39 a6 4 0 0 1 12 0Z",D,w=1.5),
 p("M16 30 L16 46 Q16 50 20 50 L100 50 Q104 50 104 46 L104 30",N),
 p("M11 33 L11 18 Q11 14 15 14 L105 14 Q109 14 109 18 L109 33",F,fo=.5)],vb=(120,62))
I("lab_culture_flask","Cell-culture flask (T75)","t75 t25 t175 tissue culture flask cells",[
 p("M36 36 L50 20 Q54 16 60 16 L116 16 Q122 16 122 22 L122 68 Q122 74 116 74 L60 74 Q54 74 50 70 L36 54 Z",fo=.8),
 p("M58 23 L113 23 Q115 23 115 25 L115 65 Q115 67 113 67 L58 67 Q56 67 54 65 L45 54 L45 36 L54 25 Q56 23 58 23Z",A,fo=.4,s=0),
 e(70,36,5,3,D,s=0),e(92,32,5,3,D,s=0),e(104,48,5,3,D,s=0),e(80,54,5,3,D,s=0),e(62,50,4,2.5,D,s=0),e(98,60,4,2.5,D,s=0),
 r(22,37,14,16), r(6,33,17,24,3,D), l(11,37,11,53,w=1.5), l(17,37,17,53,w=1.5)],vb=(130,90))
I("lab_culture_dish","Culture dish with medium","cell culture dish 10 cm medium cells adherent",[
 p("M8 26 L8 44 A47 16 0 0 0 102 44 L102 26Z",fo=.8), e(55,26,47,16), e(55,28,41,12.5,A,fo=.45,w=1.5),
 e(40,26,5,2.2,D,s=0),e(60,32,5,2.2,D,s=0),e(74,25,5,2.2,D,s=0),e(52,22,4,1.8,D,s=0),e(30,31,4,1.8,D,s=0),e(80,33,4,1.8,D,s=0)],vb=(110,66))
I("lab_6well_plate","6-well plate","six well plate multiwell culture",[r(6,8,118,74,6)]+[c(x,y,15,A,fo=.35,w=2) for y in (27,63) for x in (27.5,65,102.5)],vb=(130,90))
w96=[r(5,6,120,78,5)]
hot={(2,1),(5,3),(6,3),(9,5),(3,6),(10,1),(7,6),(1,4)}
for row in range(8):
    for col in range(12):
        w96.append(c(14.4+col*9.2,13.5+row*9,3.1,D if (col,row) in hot else A,w=1,fo=1 if (col,row) in hot else .45))
I("lab_96well_plate","96-well plate","microplate 96 well elisa assay plate",w96,vb=(130,90))
d1=d2=""
import random; random.seed(4)
for row in range(16):
    for col in range(24):
        s="M%.1f %.1f h3.6 v3.4 h-3.6Z "%(10.5+col*5.4,9.6+row*5.1)
        if random.random()<.12: d2+=s
        else: d1+=s
I("lab_384well_plate","384-well plate","microplate 384 well high throughput screen",[r(5,5,140,90,5),p(d1,A,s=0,fo=.5),p(d2,D,s=0)],vb=(150,100))
I("lab_slide","Microscope slide with coverslip","glass slide coverslip histology section sample",[
 r(6,10,108,30,2,F,fo=.7), p("M8 10 L30 10 L30 40 L8 40 Q6 40 6 38 L6 12 Q6 10 8 10Z",D,fo=.6,w=2),
 p("M52 24 Q52 16 62 17 Q74 16 73 25 Q74 33 63 33 Q52 34 52 24Z",A,w=1.5), r(42,13,42,24,1,F,fo=.35,w=1.5)],vb=(120,50))
