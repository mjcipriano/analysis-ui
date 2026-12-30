"""Clinical & translational icons -> backend/analysis_ui/icons/clinical.json

Original drawings. Run:  python scripts/icon_sources/clinical.py
"""
import sys; sys.dont_write_bytecode = True
from lib import *
L=Lib("Clinical & translational",72,"clinical.json")
BODY="#DCE6F2"; BLU="#5B8DEF"; ORG="#F2B872"; WHT="#FFFFFF"; ROSE="#E5677B"; SKIN="#F1D2B6"; DARK="#2B2D42"; MINT="#7BC6A4"; PERSON="#9DB4D6"; URINE="#F2D16B"; BRN="#B08968"
def add(id,name,kw,svg,vb=(100,100),**colors):
    c=dict(fill=BODY,accent=BLU,detail=ORG,fill2=WHT); c.update(colors); L.add(id,name,kw,svg,vb=vb,**c)
# ------------------------------------------------------------------ helpers (local to this script)
def dom(x,y,rx,ry,deg=0,fill=F,sw=2.2,**kw):
    s=ell(x,y,rx,ry,fill=fill,sw=sw,**kw)
    return rot(s,deg,x,y) if deg else s
def band(ds,w=7,fill=F,sw=2.2,**kw):
    o,f=tubes(ds,w,fill=fill,sw=sw,**kw); return o+f
def strand(d,col,w=3,sw=1.6,**kw): return stroke(d,O,w+2*sw,**kw)+stroke(d,col,w,**kw)
def head(x,y,deg,hs=4.5,col=O):
    return poly([(x,y),pol(x,y,hs*1.9,deg+180-27),pol(x,y,hs*1.9,deg+180+27)],fill=col,stroke=col,sw=1.2)
def arrow(x1,y1,x2,y2,col=O,sw=2.5,hs=4.5,**kw):
    a=math.atan2(y2-y1,x2-x1)
    return line(x1,y1,x2-math.cos(a)*hs*1.2,y2-math.sin(a)*hs*1.2,col,sw,**kw)+head(x2,y2,math.degrees(a),hs,col)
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
def heart(x,y,s,fill=D,sw=2):
    return path("M%s C%s %s %s C%s %s %sZ"%(P(x,y+s*.95),P(x-s*1.45,y-s*.05),P(x-s*.65,y-s*1.2),P(x,y-s*.4),P(x+s*.65,y-s*1.2),P(x+s*1.45,y-s*.05),P(x,y+s*.95)),fill=fill,sw=sw)
def cross(x,y,s,col=A,t=.36): return rect(x-s*t,y-s,2*s*t,2*s,fill=col,stroke=None)+rect(x-s,y-s*t,2*s,2*s*t,fill=col,stroke=None)
def check(x,y,s,col=O,sw=3): return pline([(x-s,y),(x-s*.3,y+s*.7),(x+s,y-s*.7)],col,sw)
def lines(x0,x1,ys,col=O,sw=2,**kw): return "".join(line(x0,y,x1,y,col,sw,**kw) for y in ys)
def mirror(s,W): return g(s,"translate(%s 0) scale(-1 1)"%n(W))

# ================================================================== sites & paperwork
win=lambda x,y,w=11,h=9: rect(x,y,w,h,rx=1.5,fill=A,sw=1.8)
add("clin_hospital","Hospital","clinic medical centre site ward healthcare facility",
    rect(6,52,20,40,sw=2.3)+rect(84,52,20,40,sw=2.3)+rect(24,26,62,66,rx=2,sw=2.5)+rect(44,6,22,22,rx=4,fill=F2,sw=2.3)+cross(55,17,7,D)
    +"".join(win(x,y) for x in (31,49.5,68) for y in (36,52))+win(10.5,60,10,8)+win(89.5,60,10,8)+win(10.5,74,10,8)+win(89.5,74,10,8)
    +rect(46,70,18,22,rx=2,fill=F2,sw=2.2)+line(55,70,55,92,O,1.6)+line(4,92,106,92,O,2.6),vb=(110,98),detail=ROSE)
tube1="M32,12 Q26,42 50,56 Q74,42 68,12"; tube2="M50,56 V78 Q50,100 67,100 Q84,100 84,86"
add("clin_stethoscope","Stethoscope","auscultation physician doctor examination physical exam",
    g(strand(tube1,A,3.4,1.8)+strand(tube2,A,3.4,1.8)+circ(32,11,4.6,fill=O,sw=1.5)+circ(68,11,4.6,fill=O,sw=1.5)+circ(84,74,13.5,sw=2.5)+circ(84,74,7,fill=D,sw=2),"translate(-16 0)"),
    vb=(92,112))
add("clin_crf","Case report form","CRF clipboard data collection eCRF source document chart",
    rect(12,12,62,92,rx=7,fill=D,sw=2.5)+rect(19,22,48,75,rx=3,fill=F2,sw=2)+rect(31,5,24,14,rx=4,sw=2.3)+rect(24,31,38,7,rx=2,fill=A,sw=1.6)
    +"".join(rect(24,y,7,7,rx=1.5,fill=F2,sw=1.6)+line(36,y+3.5,61,y+3.5,O,2) for y in (46,58,70,82))+check(27.5,49.5,2.6,O,1.8)+check(27.5,73.5,2.6,O,1.8)
    +rot(rect(80,38,9,44,rx=2.5,fill=A,sw=2.2)+poly([(80,82),(89,82),(84.5,93)],fill=F2,sw=2)+rect(80,38,9,8,rx=2.5,sw=2.2),18,84.5,66),vb=(104,110))
add("clin_consent_form","Informed consent form","informed consent signature ICF enrolment agreement ethics",
    path("M18,8 H62 L82,28 V102 H18Z",fill=F2)+poly([(62,8),(62,28),(82,28)],sw=2.2)+lines(28,72,(42,52,62))+lines(28,52,(32,))
    +stroke("M28,84 q4,-11 8,-1 q3,7 6,-3 q3,-8 6,2 q2,5 8,-1",A,2.4)+line(26,91,62,91,O,1.6)+circ(78,86,12.5,fill=D,sw=2.4)+check(78,87,5.5,O,2.8),
    vb=(100,110),detail=MINT)
pip=lambda x,y: circ(x,y,2.2,fill=O,stroke=None)
add("clin_randomisation","Randomisation","randomization random allocation arms RCT treatment assignment dice",
    line(27,50,40,50,O,2.5)+stroke("M66,44 Q78,26 88,25",O,2.5)+head(93,24,-8,4.4)+stroke("M66,56 Q78,74 88,75",O,2.5)+head(93,76,8,4.4)
    +circ(16,50,11,sw=2.4)+rot(rect(40,37,26,26,rx=6,fill=F2,sw=2.4)+pip(46.5,43.5)+pip(59.5,43.5)+pip(53,50)+pip(46.5,56.5)+pip(59.5,56.5),0,53,50)
    +circ(106,24,11.5,fill=A,sw=2.4)+circ(106,76,11.5,fill=D,sw=2.4),vb=(124,100),fill=PERSON)
def vial(x,liq):
    return (rect(x-17,28,34,62,rx=6,sw=2.4)+rect(x-14.6,50,29.2,37.6,rx=4,fill=liq,stroke=None)+rect(x-17,54,34,20,fill=F2,sw=1.8)+lines(x-10,x+10,(61,67),O,1.5)
            +rect(x-7,18,14,11,sw=2.2)+rect(x-11,8,22,11,rx=3,fill=O,sw=1.5,fill_opacity=.75)+rect(x-17,28,34,62,rx=6,fill=N,sw=2.4))
add("clin_placebo_drug","Placebo vs drug","placebo control active treatment vial blinded comparator",vial(29,A)+vial(81,D),vb=(110,98),detail="#E9EDF3")
def tube(layers,cap=D,label=True):
    s=rect(21,26,18,10,stroke=None)+path("M20,26 V104 Q20,118 30,118 Q40,118 40,104 V26Z")
    for i,(y,col) in enumerate(layers):
        y2=layers[i+1][0] if i+1<len(layers) else None
        s+=rect(21.8,y,16.4,y2-y,fill=col,stroke=None) if y2 else path("M21.8,%s V104 Q21.8,116.2 30,116.2 Q38.2,116.2 38.2,104 V%sZ"%(n(y),n(y)),fill=col,stroke=None)
    if label: s+=rect(20,42,20,26,fill=F2,sw=1.6)+lines(24,36,(50,56,62),O,1.3)
    s+=path("M20,26 V104 Q20,118 30,118 Q40,118 40,104 V26",fill=N)+rect(15,6,30,22,rx=5,fill=cap,sw=2.4)+"".join(line(x,10,x,24,O,1.4,stroke_opacity=.5) for x in (22,30,38))
    return s
add("clin_blood_tube","Blood collection tube","vacutainer EDTA heparin serum venipuncture phlebotomy sample cap colour",tube([(40,A)]),vb=(60,124),accent=ROSE,detail="#B49AE0")
add("clin_plasma_tube","Plasma / serum tube (layers)","centrifuged blood plasma serum buffy coat red cells separation",
    tube([(38,D),(74,F2),(79,A)],cap=F,label=False)+lines(21,39,(74,79),O,1.2),vb=(60,124),accent=ROSE,detail=URINE)
add("clin_blood_bag","Blood bag","transfusion donation blood product unit packed red cells",
    rect(41,5,18,16,rx=4,sw=2.3)+circ(50,12,3,fill=F2,sw=1.6)+rect(36,96,8,11,sw=2.2)+rect(56,96,8,11,sw=2.2)+stroke("M60,107 Q60,119 78,116",O,2.6)
    +rect(22,18,56,80,rx=13,sw=2.5)+path("M26.5,40 H73.5 V84 Q73.5,93.5 64,93.5 H36 Q26.5,93.5 26.5,84Z",fill=A,stroke=None)+rect(33,50,34,26,rx=2.5,fill=F2,sw=1.8)
    +lines(38,62,(58,64,70),O,1.4)+rect(22,18,56,80,rx=13,fill=N,sw=2.5),vb=(100,124),accent=ROSE)
add("clin_urine_cup","Urine sample cup","urinalysis specimen container urine collection",
    path("M24,28 H76 L70,88 Q69.5,92 65,92 H35 Q30.5,92 30,88Z")+poly([(27.4,54),(72.6,54),(69.4,86),(68,89.6),(32,89.6),(30.6,86)],fill=D,stroke=None)
    +rect(37,36,26,13,rx=2,fill=F2,sw=1.6)+path("M24,28 H76 L70,88 Q69.5,92 65,92 H35 Q30.5,92 30,88Z",fill=N)+rect(18,13,64,16,rx=4.5,fill=A,sw=2.4)
    +"".join(line(x,17,x,25,O,1.4,stroke_opacity=.5) for x in (30,40,50,60,70)),vb=(100,100),detail=URINE)
add("clin_swab","Swab","nasopharyngeal swab buccal throat sample collection specimen",
    rect(16,34,20,70,rx=10,sw=2.4)+path("M18.4,74 H33.6 V94 Q33.6,101.6 26,101.6 Q18.4,101.6 18.4,94Z",fill=A,stroke=None)+rect(16,34,20,70,rx=10,fill=N,sw=2.4)+rect(13,24,26,12,rx=3.5,fill=D,sw=2.3)
    +line(50,100,88,30,O,3)+rot(ell(92,22,6.5,13,fill=F2,sw=2.3),28.5,92,22),vb=(110,110))
add("clin_stool_container","Stool sample container","faecal fecal sample microbiome collection specimen",
    rect(24,26,42,72,rx=7,sw=2.4)+path("M26.4,72 H63.6 V91 Q63.6,95.6 59,95.6 H31 Q26.4,95.6 26.4,91Z",fill=D,stroke=None)+line(45,27,45,62,O,2.4)+dom(45,68,5.5,8.5,fill=F2,sw=2)
    +rect(24,26,42,72,rx=7,fill=N,sw=2.4)+rect(20,10,50,18,rx=4.5,fill=A,sw=2.4)+"".join(line(x,14,x,24,O,1.4,stroke_opacity=.5) for x in (30,40,50,60)),
    vb=(90,106),detail=BRN)
add("clin_biopsy_needle","Biopsy needle","core needle biopsy tissue sampling fine needle aspirate punch",
    rect(52,31,62,8,fill=F2,sw=2.2)+rect(90,31,13,5,fill=A,stroke=None)+poly([(114,31),(127,35),(114,39)],fill=F2,sw=2.2)+"".join(line(x,31,x,35,O,1.3) for x in (62,70,78))
    +rect(6,20,48,30,rx=8,sw=2.5)+rect(16,13,14,9,rx=2.5,fill=D,sw=2.2)+lines(16,40,(30,36,42),O,1.5,stroke_opacity=.45),vb=(134,62),accent=ROSE)
add("clin_ffpe_block","FFPE tissue block","paraffin embedded cassette histology pathology archive block",
    rect(10,12,90,78,rx=6,fill=A,sw=2.5)+rect(10,70,90,20,rx=5,fill=F2,sw=2.2)+lines(22,60,(77,83),O,1.5)+"".join(rect(16+12.6*i,16,7,3,rx=1.5,fill=O,stroke=None,fill_opacity=.3) for i in range(7))
    +rect(20,22,70,44,rx=6,sw=2.3)+blob(55,44,14,k=8,jit=.14,seed=5,ry=11,fill=D,sw=1.8),vb=(110,100),fill="#F6EEDC",accent="#8FB4E8",detail="#F2A7C3")
def slide(inner):
    return rect(5,12,120,40,rx=4,sw=2.4)+rect(5,12,30,40,rx=4,fill=F2,sw=2.4)+lines(11,29,(24,31,38),O,1.5)+inner
ts=blob(82,32,27,k=10,jit=.16,seed=8,ry=14,fill=A,sw=1.8)+dots(scatter(82,32,22,16,seed=3,mind=6,ry=10),1.9,fill=D)
add("clin_histology_slide","Histology slide (H&E)","haematoxylin eosin stained section pathology microscope slide tissue",slide(ts),vb=(130,64),fill="#EEF3FA",accent="#F2A7C3",detail="#7A5CA8")
tm="".join(circ(48+12*i,21+11*j,4.2,fill=(A,D,A,A,D,A,D)[(i*3+j*5)%7],sw=1.3) for i in range(6) for j in range(3) if (i,j) not in ((4,1),))
add("clin_tma","Tissue microarray","TMA cores multiplex pathology array slide cohort",slide(tm),vb=(130,64),fill="#EEF3FA",accent="#F2A7C3",detail="#B08AC9")
s=rect(8,8,84,84,rx=9,sw=2.5)+rect(14,14,72,72,rx=4,fill=F2,sw=2)
for i in range(5):
    for j in range(5):
        k=(i*7+j*3)%11
        s+=circ(22+14*i,22+14*j,5.4,fill=N if k==4 else (D if k in (1,6) else A),sw=1.6,stroke_dasharray="2 2" if k==4 else None)
add("clin_biobank_box","Biobank cryobox","biorepository sample storage freezer box cryovials aliquots inventory",s)
ct="M18,20 V88 L35,121 L52,88 V20Z"
add("clin_pbmc_ficoll","PBMC isolation (Ficoll layers)","density gradient Ficoll buffy coat mononuclear cells plasma PBMC separation",
    path(ct)+rect(19.8,32,30.4,27,fill=D,stroke=None)+rect(19.8,59,30.4,5.5,fill=F2,stroke=None)+poly([(19.8,82),(50.2,82),(50.2,87.6),(35,117.2),(19.8,87.6)],fill=A,stroke=None)
    +lines(19,51,(59,64.5,82),O,1.3)+path(ct,fill=N)+rect(13,6,44,15,rx=4.5,fill=F2,sw=2.4)+"".join(line(x,9.5,x,17.5,O,1.4,stroke_opacity=.5) for x in (22,30,40,48)),
    vb=(70,126),accent=ROSE,detail=URINE)
fr=lambda x,y,a,c: rot(stroke(wave(x-9,y,x+9,3,1.5,steps=6),c,2.2)+stroke(wave(x-9,y,x+9,-3,1.5,steps=6),c,2.2),a,x,y)
add("clin_liquid_biopsy","Liquid biopsy (cell-free DNA)","cfDNA ctDNA circulating tumour DNA blood test minimal residual disease",
    drop(50,58,34,sw=2.6)+fr(42,56,-30,F2)+fr(60,72,20,F2)+fr(44,86,10,D)+fr(56,40,60,F2),vb=(100,110),accent=ROSE,detail=URINE)
# ================================================================== imaging & monitoring
add("clin_ct_scanner","CT scanner","computed tomography CAT scan imaging radiology gantry",
    rect(38,82,14,8,sw=2)+rect(84,82,14,8,sw=2)+rect(30,6,76,78,rx=16,sw=2.5)+circ(68,45,25,fill=F2,sw=2.3)+circ(68,45,19,fill=N,sw=1.4,stroke_opacity=.45)
    +circ(96,15,2.6,fill=D,sw=1.2)+rect(8,62,24,28,rx=3,sw=2.3)+rect(4,54,78,9,rx=4,fill=A,sw=2.3),vb=(112,96))
add("clin_mri_scanner","MRI scanner","magnetic resonance imaging MR fMRI bore radiology",
    rect(34,6,92,82,rx=11,sw=2.5)+rect(102,6,24,82,rx=10,fill=O,stroke=None,fill_opacity=.12)+line(102,8,102,86,O,1.6,stroke_opacity=.5)
    +circ(68,46,27,fill=F2,sw=2.3)+circ(68,46,19,fill=O,stroke=None,fill_opacity=.28)+lines(108,120,(20,28),O,1.6)+circ(114,72,4,fill=D,sw=1.5)
    +rect(8,64,22,26,rx=3,sw=2.3)+rect(4,55,84,9,rx=4,fill=A,sw=2.3),vb=(132,96))
add("clin_pet_scan","PET scan","positron emission tomography FDG tracer uptake nuclear medicine whole-body imaging",
    g(union([("c",40,15,11.5),("r",24,30,32,56,11),("r",10,31,11,46,5.5),("r",59,31,11,46,5.5),("r",25,78,13.5,46,6.5),("r",41.5,78,13.5,46,6.5)],sw=2.2)
    +circ(40,14,6,fill=A,stroke=None)+circ(45,47,5.5,fill=A,stroke=None)+circ(40,80,4.5,fill=A,stroke=None)+circ(32,42,7,fill=D,stroke=None,fill_opacity=.4)+circ(32,42,3.6,fill=D,stroke=None),"translate(0 2)"),
    vb=(80,132),fill="#4A4E69",accent=URINE,detail=ROSE)
add("clin_ultrasound_probe","Ultrasound probe","sonography transducer echocardiography imaging scan",
    g(stroke("M56,16 Q58,3 74,6 Q90,10 88,28",O,3)+path("M43,14 H63 L67,62 H39Z")+path("M31,60 H75 Q80,80 53,84 Q26,80 31,60Z",fill=A,sw=2.4)
    +"".join(stroke(arc(53,62,r,62,118),D,2.8) for r in (31,40,49)),"translate(-6 0)"),vb=(106,116))
rib=lambda y: stroke("M50,%s Q30,%s 24,%s"%(n(y),n(y-7),n(y+9)),F2,3)
add("clin_xray_film","X-ray film","radiograph chest X-ray radiology imaging",
    rect(10,8,80,96,rx=5,sw=2.5)+ell(59,58,10,13,fill=F2,stroke=None,fill_opacity=.25)+"".join(rib(y)+mirror(rib(y),100) for y in (36,48,60,72))
    +stroke("M50,27 Q36,20 22,27 M50,27 Q64,20 78,27",F2,3)+line(50,22,50,92,F2,5)+rect(76,13,9,9,rx=2,fill=D,sw=1.4),vb=(100,112),fill="#3F4A6B")
ecg=[(19,42),(27,42),(31,36),(35,42),(40,42),(44,22),(48,58),(52,42),(59,42),(63,35),(67,42),(74,42)]
add("clin_ecg_monitor","ECG monitor","electrocardiogram EKG vital signs heart rhythm patient monitor telemetry",
    rect(48,72,14,12,sw=2.2)+rect(32,83,46,8,rx=4,sw=2.3)+rect(8,8,94,66,rx=8,sw=2.5)+rect(15,15,64,52,rx=3,fill=F2,sw=2)+pline(ecg,A,2.6)
    +rect(84,17,13,9,rx=2,fill=D,sw=1.6)+rect(84,31,13,9,rx=2,fill=A,sw=1.6)+circ(90.5,54,5,fill=F2,sw=1.6),vb=(110,98),accent=MINT,fill2=DARK)
el=[(33,42),(50,33),(67,42),(41,50),(59,50)]
add("clin_eeg_cap","EEG cap","electroencephalography electrodes brain activity neurophysiology scalp recording",
    "".join(line(x,y,50,9,O,1.4) for x,y in el)+path("M16,112 Q18,92 50,92 Q82,92 84,112Z",fill=D,sw=2.4)+circ(21,62,5,sw=2)+circ(79,62,5,sw=2)+circ(50,60,29,sw=2.5)
    +stroke("M21,58 Q24,94 50,94 Q76,94 79,58",O,1.8)+path("M20,58 Q20,24 50,24 Q80,24 80,58 Q50,47 20,58Z",fill=A,sw=2.4)+dots(el,4,fill=F2,stroke=O,sw=1.6)
    +dots([(40,66),(60,66)],2.2,fill=O)+stroke("M42,77 Q50,83 58,77",O,2)+circ(50,8,3.4,fill=O,stroke=None),vb=(100,116),fill=SKIN,detail=PERSON)
add("clin_bp_cuff","Blood pressure cuff","sphygmomanometer hypertension blood pressure measurement vital signs",
    stroke("M58,58 Q78,64 84,50",O,2.6)+stroke("M40,76 Q46,94 72,90",O,2.6)+rect(8,30,52,46,rx=9,fill=A,sw=2.5)+rect(8,45,52,13,fill=O,stroke=None,fill_opacity=.18)
    +lines(16,52,(38,68),O,1.5,stroke_opacity=.5)+dom(86,88,14,9,fill=O,sw=1.5,fill_opacity=.8)+circ(90,32,21,sw=2.5)+circ(90,32,14.5,fill=F2,sw=1.8)
    +ring(8,line(90,20,90,23,O,1.4),90,32)+line(90,32,98,24,D,2.6)+circ(90,32,2.4,fill=O,stroke=None),vb=(118,104),detail=ROSE)
add("clin_pulse_oximeter","Pulse oximeter","SpO2 oxygen saturation finger clip vital signs monitoring",
    path("M3,44 H72 Q86,44 86,54 Q86,64 72,64 H3Z")+stroke("M70,48 q7,0 9,5",O,1.5,stroke_opacity=.5)+rect(42,60,60,17,rx=8,fill=A,sw=2.4)
    +rect(42,20,60,27,rx=9,fill=A,sw=2.4)+rect(51,26,34,15,rx=2.5,fill=F2,sw=1.8)+pline([(54,35),(60,35),(63,30),(66,38),(69,35),(74,35)],D,1.8)+circ(93,33,3,fill=D,sw=1.3)
    +circ(103,53,4.5,fill=O,sw=1.5),vb=(112,88),fill=SKIN,detail=MINT,fill2=DARK)
add("clin_glucometer","Glucometer","blood glucose meter diabetes test strip point of care",
    rect(38,5,13,26,rx=2,fill=F2,sw=2.2)+rect(41,5,7,6,fill=A,stroke=None)+rect(17,26,56,86,rx=13,sw=2.5)+rect(25,36,40,28,rx=3.5,fill=F2,sw=2)
    +lines(31,45,(45,),O,3)+lines(31,59,(55,),O,3)+circ(45,86,9,fill=D,sw=2.2)+drop(66,12,5),vb=(90,118),accent=ROSE)
add("clin_thermometer","Clinical thermometer","body temperature fever digital thermometer vital signs",
    g(rot(rect(0,51,26,7,rx=3.5,sw=2.2)+rect(-9,51.5,12,6,rx=3,fill=D,sw=2)+rect(22,43,66,23,rx=11.5,sw=2.5)+rect(40,48,28,13,rx=2.5,fill=F2,sw=1.8)
    +lines(45,53,(54.5,),O,2.4)+lines(57,63,(54.5,),O,2.4)+circ(78,54.5,3.6,fill=A,sw=1.6),-42,56,36),"translate(-7 -8)"),vb=(100,104))
add("clin_smartwatch","Wearable / smartwatch","wearable sensor activity tracker digital health remote monitoring heart rate",
    rect(25,4,30,30,rx=6,fill=A,sw=2.4)+rect(25,86,30,30,rx=6,fill=A,sw=2.4)+rect(63,52,6,13,rx=2.5,sw=2)+rect(15,27,50,66,rx=14,sw=2.5)+rect(21,33,38,54,rx=9,fill=F2,sw=2)
    +pline([(24,62),(31,62),(35,54),(40,70),(44,62),(56,62)],D,2.4)+heart(40,45,4.2,D,1.2),vb=(80,120),fill2=DARK,detail=ROSE)
add("clin_smartphone_app","Smartphone health app","mHealth ePRO patient reported outcomes digital app diary",
    rect(10,5,50,110,rx=10,sw=2.5)+rect(15,15,40,86,rx=3,fill=F2,sw=2)+rect(16,16,38,15,rx=2,fill=A,stroke=None)+line(22,23.5,40,23.5,F2,2.6)
    +"".join(rect(21+9*i,70-h,6,h,rx=1.5,fill=D,sw=1.3) for i,h in enumerate((10,18,13,24)))+line(19,71,51,71,O,1.5)+lines(21,49,(82,90),O,2)+heart(27,40,4,D,1.3)+lines(36,50,(38,44),O,2)
    +circ(35,108,2.6,fill=F2,sw=1.3)+line(30,10,40,10,O,1.8),vb=(70,120),detail=ROSE)
add("clin_telemedicine","Telemedicine","telehealth video consultation remote visit virtual clinic",
    poly([(50,74),(70,74),(73,86),(47,86)],sw=2.2)+rect(38,85,44,7,rx=3.5,sw=2.3)+rect(8,8,104,68,rx=8,sw=2.5)+rect(15,15,90,54,rx=3,fill=F2,sw=2)
    +path("M26,69 Q27,48 46,48 Q65,48 66,69Z",fill=A,sw=2.2)+circ(46,36,10.5,fill=D,sw=2.2)+stroke("M39,50 Q40,60 46,60 Q52,60 53,50",O,1.6)+circ(46,61,2.4,fill=O,stroke=None)
    +rect(74,24,24,18,rx=5,sw=2)+poly([(79,41),(78,49),(87,41)],sw=2)+rect(79,40,7,2.4,stroke=None)+cross(86,33,5,O,.28),vb=(120,98),detail=SKIN)
add("clin_ventilator","Ventilator","mechanical ventilation respirator ICU intensive care breathing support",
    g(strand("M76,32 Q98,34 95,60 Q93,76 97,84",F,4.5,1.8)+dom(97,93,7.5,9.5,fill=D,sw=2.2)+rect(46,58,8,40,sw=2.2)+rect(24,96,52,8,rx=4,sw=2.3)+circ(31,110,5,fill=O,sw=1.5)+circ(69,110,5,fill=O,sw=1.5)
    +rect(20,6,58,54,rx=8,sw=2.5)+rect(27,13,44,25,rx=3,fill=F2,sw=2)+stroke("M30,31 q4,-13 8,0 h4 q4,-13 8,0 h4 q4,-13 8,0",A,2.2)
    +"".join(circ(x,49,4.6,fill=D,sw=1.8) for x in (35,49,63)),"translate(-7 0)"),vb=(110,118),fill2=DARK,accent=MINT)
add("clin_dialysis_machine","Dialysis machine","haemodialysis hemodialysis renal replacement kidney failure dialyser",
    circ(22,113,5,fill=O,sw=1.5)+circ(58,113,5,fill=O,sw=1.5)+rect(10,6,60,104,rx=8,sw=2.5)+rect(18,14,44,26,rx=3,fill=F2,sw=2)+lines(24,50,(23,31),O,2)
    +strand("M52,62 Q74,58 76,30 Q77,12 89,16",D,2.6,1.4)+strand("M89,88 Q89,104 70,96",A,2.6,1.4)
    +circ(40,64,13,fill=F2,sw=2.3)+ring(3,line(40,54,40,64,O,2),40,64)+circ(40,64,3,fill=O,stroke=None)+lines(22,58,(90,98),O,1.6,stroke_opacity=.5)
    +rect(82,20,14,66,rx=5,fill=F2,sw=2.3)+"".join(line(x,30,x,76,O,1.2,stroke_opacity=.45) for x in (86.5,89,91.5))+rect(80,15,18,9,rx=3,fill=D,sw=2)+rect(80,82,18,9,rx=3,fill=A,sw=2),
    vb=(108,122),detail=ROSE)
add("clin_surgery","Surgery","operation surgical procedure scalpel incision drape operating theatre",
    rect(8,34,104,60,rx=9,fill=A,sw=2.5)+rect(36,50,48,30,rx=7,sw=2.3)+line(46,65,74,65,D,2.8)+"".join(line(x,61,x,69,O,1.3) for x in (52,60,68))
    +g(rect(22,-4.5,38,9,rx=3.5,fill=F2,sw=2.2)+path("M22,-4.5 L2,-2 Q8,5 22,4.5Z",fill=F2,sw=2.2)+lines(32,52,(0,),O,1.5,stroke_opacity=.5),"translate(56 38) rotate(-24)"),
    vb=(120,100),fill=SKIN,accent="#8FC1B5",detail=ROSE)
add("clin_transplant_cooler","Organ transplant cooler","organ donation transport transplantation donor graft cold storage",
    band(["M30,26 Q30,7 55,7 Q80,7 80,26"],4.5,fill=F2,sw=2)+rect(12,36,86,56,rx=8,fill=A,sw=2.5)+rect(7,23,96,17,rx=6,fill=F2,sw=2.5)+circ(55,66,17.5,fill=F2,sw=2.2)+heart(55,66,9.5,D,2),
    vb=(110,100),detail=ROSE)
s=rect(4,10,132,42,rx=7,sw=2.5)
for i in range(7):
    x=9+17.6*i; s+=rect(x,15,15.6,32,rx=3,fill=F2,sw=1.8)
    s+=(circ(x+7.8,37,4.6,fill=A,sw=1.5) if i%2==0 else rot(rect(x+2.3,34.5,11,5.6,rx=2.8,fill=D,sw=1.5),-30,x+7.8,37.3))+(circ(x+7.8,25,3,fill=D,sw=1.3) if i in (1,4,6) else "")
add("clin_pill_organiser","Pill organiser","medication adherence weekly pill box dosette compliance polypharmacy",s,vb=(140,62))
def capsule(x,y): return rect(x-10,y-5,20,10,rx=5,fill=F2,sw=2)+path("M%s H%s Q%s %s Q%s %sZ"%(P(x,y-5),n(x-5),P(x-10,y-5),P(x-10,y),P(x-10,y+5),P(x-5,y+5))+"",fill=A,stroke=None)+path("M%s V%s"%(P(x,y-5),n(y+5)),fill=N,sw=1.6)+rect(x-10,y-5,20,10,rx=5,fill=N,sw=2)
s=line(8,50,126,50,O,2.6)+head(134,50,0,4.6)+"".join(line(x,44,x,56,O,2.4)+rot(capsule(x,26),-25,x,26) for x in (24,54,84,114))
add("clin_dosing_schedule","Dosing schedule","dose regimen treatment schedule QD BID interval timeline administration",g(s,"translate(0 -7)"),vb=(140,62))
pk=[(14,86),(21,52),(29,28),(38,21),(48,28),(60,44),(74,60),(88,71),(101,78)]
add("clin_pk_curve","Pharmacokinetic curve","PK concentration time profile Cmax AUC half-life absorption elimination",
    path(smooth(pk,closed=False,t=.9)+" L101,86 L14,86Z",fill=A,stroke=None,fill_opacity=.28)+line(38,21,38,86,O,1.4,stroke_dasharray="3 3",stroke_opacity=.6)
    +stroke(smooth(pk,closed=False,t=.9),A,3)+circ(38,21,4,fill=D,sw=1.8)+pline([(14,8),(14,86),(106,86)],O,2.6),vb=(112,94))
s=""
for i in range(4):
    x=12+23*i; h=16+16*i
    s+=rect(x,84-h,21,h,rx=2,fill=A,sw=2.2)+"".join(circ(x+4.2+6.3*k,84-h-7,2.9,fill=(F2 if (i==3 and k==2) else D),sw=1.3) for k in range(3))
add("clin_dose_escalation","Dose escalation (3+3)","phase I dose finding 3+3 design cohort MTD DLT dose limiting toxicity",s+line(6,84,106,84,O,2.6),vb=(112,92),fill2=ROSE)
rows=[(16,30,62,46,4.5),(30,52,88,68,3.2),(44,26,54,40,5.2),(58,40,74,55,3.8)]
add("clin_forest_plot","Forest plot","meta-analysis hazard ratio odds ratio confidence interval subgroup analysis effect size",
    line(62,6,62,84,O,1.6,stroke_dasharray="4 3",stroke_opacity=.7)+"".join(line(a,y,b,y,O,2)+rect(c-s_,y-s_,2*s_,2*s_,fill=A,sw=1.6) for y,a,b,c,s_ in rows)
    +poly([(38,74),(48,68.5),(58,74),(48,79.5)],fill=D,sw=1.8)+line(8,88,104,88,O,2.6),vb=(112,96))
s=rect(8,8,94,84,rx=9,sw=2.5)
for i,(y,ln) in enumerate(((22,40),(40,18),(58,50),(76,30))):
    c=A if i%2==0 else D
    s+=circ(22,y,5.2,fill=c,sw=1.8)+rect(34,y-4.5,58,9,rx=4.5,fill=F2,sw=1.6)+rect(34,y-4.5,ln,9,rx=4.5,fill=c,sw=1.6)
add("clin_biomarker_panel","Biomarker panel","biomarkers assay panel signature laboratory results stratification",s,vb=(110,100))
add("clin_cdx_kit","Companion diagnostic kit","CDx companion diagnostic test kit precision medicine patient selection",
    poly([(10,40),(19,24),(85,24),(76,40)],fill=F2,sw=2.3)+rect(25,10,17,34,rx=3,fill=F2,sw=2.2)+rect(30,16,7,13,rx=1.5,sw=1.5)+line(31,21,36,21,D,1.8)
    +rect(50,8,12,36,rx=5,fill=A,sw=2.2)+rect(48,6,16,8,rx=2.5,sw=2)+rect(10,40,66,52,rx=5,sw=2.5)+rect(21,56,44,20,rx=3,fill=F2,sw=1.8)+lines(27,59,(63,69),O,1.6)
    +line(79,70,86,66,O,2,stroke_dasharray="2 3")+rot(rect(86,52,27,13,rx=6.5,fill=D,sw=2.3)+line(99.5,52,99.5,65,O,1.8),-35,99.5,58.5),vb=(120,100))
add("clin_lateral_flow","Lateral-flow test","rapid antigen test LFA point of care pregnancy test strip two lines",
    rect(12,6,36,118,rx=9,fill=F2,sw=2.5)+rect(22,24,16,46,rx=3,sw=2)+line(24.5,37,35.5,37,A,3.4,stroke_linecap="butt")+line(24.5,53,35.5,53,D,3.4,stroke_linecap="butt")
    +lines(41,44,(37,53),O,1.6)+ell(30,96,7.5,10,sw=2)+drop(30,97,3.2,fill=D,sw=1.2),vb=(60,130),detail=ROSE)
sig=smooth([(58,40),(68,39),(76,34),(82,22),(88,16),(97,15)],closed=False,t=.9)
add("clin_pcr_test_kit","PCR test kit","RT-PCR molecular test swab tube diagnostic amplification viral testing",
    g(rect(52,8,52,40,rx=5,fill=F2,sw=2.3)+line(57,30,99,30,O,1.3,stroke_dasharray="3 3",stroke_opacity=.6)+stroke(sig,D,2.6)
    +rect(22,30,22,70,rx=10,sw=2.4)+path("M24.4,70 H41.6 V89 Q41.6,97.6 33,97.6 Q24.4,97.6 24.4,89Z",fill=A,stroke=None)+rect(22,30,22,70,rx=10,fill=N,sw=2.4)+rect(18,19,30,13,rx=3.5,fill=D,sw=2.3)
    +line(58,102,90,66,O,3)+rot(ell(94,61,5.5,11,fill=F2,sw=2.2),41.5,94,61),"translate(-6 0)"),vb=(110,108))
syr=line(0,0,16,0,O,1.8)+rect(16,-6.5,36,13,rx=2,fill=F2,sw=2.2)+rect(18,-4.4,20,8.8,fill=D,stroke=None)+line(38,-4.4,38,4.4,O,1.6)+line(52,0,66,0,O,2.6)+line(52,-9,52,9,O,2.6)+line(66,-7,66,7,O,2.8)
add("clin_vaccination","Vaccination","vaccine injection intramuscular immunisation jab deltoid shot",
    path("M8,96 V46 Q8,14 38,14 Q66,14 68,46 L72,96Z")+path("M8,50 V46 Q8,14 38,14 Q66,14 68,46 V50 Q38,60 8,50Z",fill=A,sw=2.4)
    +g(syr,"translate(58 70) rotate(-24)"),vb=(126,102),fill=SKIN,detail=BLU,accent=MINT)
add("clin_mother_infant","Mother and infant","maternal neonatal newborn breastfeeding perinatal paediatric baby",
    path("M30,26 Q28,4 46,5 Q64,4 62,26 Q62,38 56,40 H36 Q30,38 30,26Z",fill=D,sw=2.3)+path("M20,116 Q18,62 46,42 Q78,60 76,116Z",fill=A,sw=2.5)+circ(46,24,13,sw=2.4)
    +rot(ell(58,78,20,12.5,fill=F2,sw=2.3),-24,58,78)+circ(73,66,8.5,sw=2.2)+stroke("M70,67 q3,2 6,0",O,1.3)+band(["M34,66 Q42,96 68,90"],7,fill=A,sw=2.2),
    vb=(96,122),fill=SKIN,accent="#E79AA9",detail="#7A5C48")
add("clin_elderly","Elderly person with cane","older adult geriatric ageing aging frailty senior",
    stroke("M56,66 Q58,57 66,60 V124",O,3.2)+circ(44,16,11.5,sw=2.4)
    +path("M30,36 Q34,28 44,30 Q54,30 56,40 L57,80 L60,120 Q60,125 54,125 Q49,125 48,120 L44,88 L40,120 Q39,125 34,125 Q28,125 28,120 L31,80Z",sw=2.4)
    +band(["M49,44 L60,66"],7.5,sw=2.2),vb=(92,132),fill=PERSON)
add("clin_wheelchair_user","Wheelchair user","disability mobility impairment accessibility rehabilitation",
    line(28,40,28,72,O,3)+line(28,72,70,72,O,3)+line(70,72,82,100,O,3)+line(78,100,92,100,O,3)+circ(44,16,11.5,sw=2.4)
    +band(["M44,38 V64 H72 V94"],13,sw=2.3)+band(["M46,42 L60,58"],7,sw=2.1)
    +circ(44,90,24,fill=N,stroke=O,sw=7)+circ(44,90,24,fill=N,stroke=A,sw=3)+circ(44,90,4,fill=O,stroke=None)+circ(84,110,6.5,fill=A,sw=2.6),vb=(104,122),fill=PERSON)
add("clin_pedigree","Family pedigree","family history inheritance genetic counselling proband affected carrier genogram",
    line(38,19,72,19,O,2.4)+line(55,19,55,45,O,2.4)+line(20,45,90,45,O,2.4)+"".join(line(x,45,x,58,O,2.4) for x in (20,55,90))
    +rect(18,9,20,20,rx=2,fill=F2,sw=2.4)+circ(82,19,10.5,fill=A,sw=2.4)+rect(10,58,20,20,rx=2,fill=A,sw=2.4)+circ(55,68.5,10.5,fill=F2,sw=2.4)
    +rect(80,58,20,20,rx=2,fill=F2,sw=2.4)+circ(90,68,3,fill=A,stroke=None)+arrow(4,98,13,84,hs=3.8,sw=2.2),vb=(110,104))
add("clin_epi_map","Epidemiology map","population incidence prevalence outbreak surveillance geographic cases choropleth",
    poly([(8,32),(40,10),(62,24),(56,56),(24,62)],sw=2.3)+poly([(62,24),(104,16),(112,52),(78,64),(56,56)],fill=F2,sw=2.3)+poly([(24,62),(56,56),(78,64),(84,92),(36,94)],fill=A,sw=2.3)
    +"".join(circ(x,y,r,fill=D,sw=1.5,fill_opacity=.85) for x,y,r in [(36,36,9),(86,40,5),(58,76,11.5),(98,30,3.2),(44,52,3.2),(70,44,3.2)]),
    vb=(120,102),accent="#B9CCF5",detail=ROSE)
add("clin_approval_stamp","Regulatory approval","approved authorisation FDA EMA marketing approval stamp clearance",
    circ(38,18,12.5,fill=A,sw=2.5)+rect(32.5,27,11,24,fill=A,sw=2.4)+rect(13,49,50,15,rx=5,fill=A,sw=2.5)+rect(10,63,56,7,rx=2,fill=O,sw=1.5)
    +circ(82,84,21,fill=N,stroke=D,sw=3)+circ(82,84,15.5,fill=N,stroke=D,sw=1.4,stroke_dasharray="3 2.5")+check(82,85,8,D,3.6),vb=(110,110),detail=MINT)
pan=lambda x: line(x,24,x-13,55,O,1.8)+line(x,24,x+13,55,O,1.8)+path("M%s H%s Q%s %s Q%s %sZ"%(P(x-15,55),n(x+15),P(x+15,69),P(x,69),P(x-15,69),P(x-15,55)),fill=A,sw=2.3)
add("clin_ethics","Ethics / IRB","ethics committee institutional review board IRB REC approval oversight balance",
    line(55,16,55,86,O,3.2)+line(22,24,88,24,O,3.2)+rect(33,84,44,9,rx=4.5,sw=2.4)+pan(22)+pan(88)+circ(55,14,5.5,fill=D,sw=2)+heart(55,50,8,D,2),
    vb=(110,100),detail=ROSE)
add("clin_data_lock","Data safety lock","data protection privacy GDPR HIPAA database lock DSMB security",
    path("M16,22 V74 Q16,86 48,86 Q80,86 80,74 V22Z")+ell(48,22,32,10.5,sw=2.5)+stroke("M16,40 Q16,51 48,51 Q80,51 80,40",O,2)+stroke("M16,58 Q16,69 48,69 Q80,69 80,58",O,2)
    +band(["M62,76 V65 Q62,54 73,54 Q84,54 84,65 V76"],4,fill=F2,sw=2)+rect(54,74,38,29,rx=5.5,fill=D,sw=2.5)+circ(73,85,4,fill=O,stroke=None)+line(73,86,73,95,O,3),
    vb=(100,110))
s="".join(poly([(x,12),(x+25,12),(x+37,32),(x+25,52),(x,52),(x+12,32)] if i else [(x,12),(x+25,12),(x+37,32),(x+25,52),(x,52)],fill=c,sw=2.4) for i,(x,c) in enumerate(((6,F),(39,A),(72,D),(105,F2))))
add("clin_trial_phases","Clinical trial phases","phase I II III IV drug development pipeline stages translational",s,vb=(148,64),fill="#B9CCF5",fill2=MINT)
import more_clinical
more_clinical.build(L)
L.save()
