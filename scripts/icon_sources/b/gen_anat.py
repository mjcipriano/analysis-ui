from common import *
L=Lib("anatomy.json","Organs & tissues",70,{"fill":"#F4B8A8","accent":"#D1495B","detail":"#F9E0CF","outline":"#3D405B","fill2":"#7FA6D9"})
I=L.icon
# ---- nervous / sensory
I("organ_brain","Brain (side view)","brain cerebrum cortex neuroscience cns lateral",[
 p("M60 60 L72 60 L77 84 Q72 88 66 86Z",D),
 e(84,66,15,10,D), p("M72 64 Q84 60 97 64",N,w=1.5), p("M71 69 Q84 66 98 69",N,w=1.5), p("M74 73 Q84 71 95 73",N,w=1.5),
 p("M12 46 Q10 22 38 13 Q62 5 84 17 Q103 28 101 48 Q99 60 84 62 L78 62 Q70 70 56 66 Q40 71 28 63 Q12 58 12 46Z"),
 curve([(52,10),(49,26),(57,40)],w=2), curve([(26,50),(46,45),(68,50)],w=2), curve([(28,26),(34,34),(30,42)],w=2), curve([(70,18),(74,28),(84,32)],w=2), curve([(76,44),(84,48),(94,44)],w=2), curve([(38,56),(48,58),(58,56)],w=2), curve([(64,22),(62,32)],w=2)],vb=(112,96),colors={"fill":"#F4B8C0","detail":"#E8A0A8"})
I("organ_brain_coronal","Brain (coronal section)","brain slice coronal section cortex ventricles white matter",[
 p("M50 13 Q30 4 15 19 Q3 36 11 57 Q19 78 40 80 L50 78 L60 80 Q81 78 89 57 Q97 36 85 19 Q70 4 50 13Z"),
 p("M50 24 Q34 16 24 27 Q15 40 22 55 Q28 68 41 70 L50 67 L59 70 Q72 68 78 55 Q85 40 76 27 Q66 16 50 24Z",D,w=1.8),
 p("M47 40 Q36 30 28 38 Q36 40 42 50 Q47 48 47 40Z",A,w=1.8), p("M53 40 Q64 30 72 38 Q64 40 58 50 Q53 48 53 40Z",A,w=1.8),
 l(50,13,50,24,w=2), e(38,58,6,5,F,w=1.5), e(62,58,6,5,F,w=1.5), l(50,50,50,67,w=1.5,so=.5)],vb=(100,90),colors={"fill":"#E8B4BC","detail":"#FBEDE6","accent":"#7FA6D9"})
I("organ_spinal_cord","Spinal cord (section)","spinal cord cross section gray matter dorsal horn ventral",[
 ribbon([(20,26),(8,14)],[6,5],F2,w=2), ribbon([(80,26),(92,14)],[6,5],F2,w=2), ribbon([(20,54),(6,62)],[6,5],F2,w=2), ribbon([(80,54),(94,62)],[6,5],F2,w=2),
 e(50,40,38,29,D),
 p("M50 33 Q45 21 34 17 Q27 19 32 29 Q39 38 33 48 Q25 56 30 63 Q41 63 46 51 Q50 47 54 51 Q59 63 70 63 Q75 56 67 48 Q61 38 68 29 Q73 19 66 17 Q55 21 50 33Z",F,w=2),
 c(50,42,2,O,s=0), l(50,62,50,69,w=2), l(50,11,50,18,w=1.5)],vb=(100,80),colors={"fill":"#E8A0A8","detail":"#FBEDE6","fill2":"#F2D06B"})
I("organ_eye","Eye","eye front view iris pupil vision ophthalmology",[
 p("M8 40 Q50 2 112 40 Q50 78 8 40Z",F2), c(60,40,19,A), c(60,40,9,O,s=0), c(66,33,3.5,F2,s=0),
 p("M8 40 Q50 2 112 40 Q50 78 8 40Z",N), p("M14 30 Q50 -2 106 30",N,w=2,so=.0001)],vb=(120,80),colors={"fill2":"#FFFFFF","accent":"#5B8DEF"})
I("organ_eye_section","Eye (cross-section)","eyeball retina lens cornea optic nerve section",[
 ribbon([(82,52),(97,58)],[12,11],D,w=2,cap=False),
 p("M30 27 Q6 50 30 73Z",F2,fo=.5), c(52,50,35,F),
 p("M41.7 21.8 A30 30 0 1 1 41.7 78.2",N,A,w=3.5), 
 l(23,31,29,39,D,w=4), l(23,69,29,61,D,w=4), e(29,50,6,12.5,F2,w=2)],colors={"fill":"#FBF6F0","accent":"#D1495B","detail":"#F2C84B","fill2":"#9CC3F0"})
sp=[(72+(19-1.25*i)*math.cos(i*0.8+0.6), 64+(19-1.25*i)*math.sin(i*0.8+0.6)) for i in range(15)]
I("organ_ear","Ear and cochlea","ear cochlea hearing auditory inner ear pinna",[
 ribbon([(36,56),(48,58),(56,62)],[9,8,7],D,w=2,cap=False),
 p("M34 10 Q10 10 10 38 Q10 52 20 62 Q26 72 24 88 Q24 94 30 94 Q40 94 42 80 Q44 66 38 58 Q30 48 32 38 Q34 28 42 28 Q46 30 44 36 Q52 34 52 24 Q50 10 34 10Z"),
 curve([(22,26),(18,40),(26,54),(32,64)],w=2), ribbon(sp,[9,9,8.5,8.5,8,8,7.5,7,6.5,6,5.5,5,4.5,4,3],A,w=2,n=6), 
 curve([(66,46),(62,32),(72,24),(80,34),(76,46)],F2,3.5), curve([(78,46),(84,36),(94,40),(92,50)],F2,3.5)],vb=(100,100),colors={"fill":"#F4C8B0","accent":"#B79AD9","fill2":"#B79AD9"})
# ---- thorax
I("organ_heart","Heart","heart cardiac cardiovascular ventricle",[
 ribbon([(34,36),(31,10)],[11,10],F2,cap=False), ribbon([(48,34),(42,20),(26,18),(12,20)],[11,10,9,8],F2,cap=False),
 ribbon([(58,36),(56,18),(68,10),(80,18),(82,30)],[12,12,11,10,9],A,cap=False), ribbon([(60,14),(60,6)],[5,5],A,w=2,cap=False), ribbon([(70,11),(72,4)],[5,5],A,w=2,cap=False),
 p("M50 36 Q40 24 27 29 Q11 37 17 60 Q26 82 56 94 Q80 80 86 58 Q90 38 74 32 Q60 27 50 36Z"),
 curve([(50,36),(52,56),(44,74)],w=2,so=.5), curve([(52,50),(64,56),(70,68)],w=2,so=.5), p("M24 44 Q22 54 28 64",N,F2,w=2.5,so=.0001)],colors={"fill":"#E8707A","accent":"#D1495B"})
lung="M49 34 Q38 14 24 30 Q8 54 10 88 Q28 96 49 82Z"
tree=[curve([(55,34),(44,42),(36,56),(30,70)],w=2), curve([(40,48),(30,46),(24,52)],w=2), curve([(36,58),(42,66),(42,76)],w=2)]
I("organ_lungs","Lungs","lung respiratory airway bronchi pulmonary trachea",[
 p(lung), mirror([p(lung)],110)]+tree+[mirror(tree,110), r(50,5,10,31,3,D), l(50,13,60,13,w=1.5), l(50,20,60,20,w=1.5), l(50,27,60,27,w=1.5)],vb=(110,102),colors={"fill":"#F4AFAF","detail":"#DCE6F2"})
# ---- abdomen
I("organ_liver","Liver","liver hepatic hepatocyte lobe gallbladder",[
 e(60,70,6.5,10,D,t="rotate(-15 60 70)"),
 p("M8 40 Q8 18 40 15 Q76 12 98 25 Q107 32 100 42 Q88 60 62 62 Q52 62 44 72 Q30 85 15 71 Q8 58 8 40Z"),
 curve([(54,14),(50,40),(54,62)],w=2), p("M18 34 Q22 24 36 22",N,D,w=3,so=.5)],vb=(112,92),colors={"fill":"#B5564E","detail":"#8DBF7A"})
I("organ_stomach","Stomach","stomach gastric digestion gi tract",[
 p("M40 8 L53 8 Q52 22 62 24 Q86 30 84 56 Q82 82 54 86 Q40 88 31 78 L19 84 L13 72 L25 65 Q27 50 39 42 Q45 30 40 8Z"),
 curve([(48,40),(42,54),(46,72)],w=2,so=.5), curve([(60,34),(56,52),(60,74)],w=2,so=.5), curve([(72,38),(70,54),(72,68)],w=2,so=.5), l(22,69,28,81,w=2)],colors={"fill":"#F4B0A0"})
SI=[(22,18),(50,14),(78,20),(80,34),(52,32),(24,36),(20,50),(50,48),(78,52),(80,66),(52,64),(24,68),(22,82),(48,82),(64,86)]
I("organ_small_intestine","Small intestine","intestine jejunum ileum duodenum gut bowel",[ribbon(SI,12,n=10)]+[curve([q],w=1) for q in ()],colors={"fill":"#F4B8A8"})
CO=[(26,84),(24,56),(26,30),(50,24),(74,28),(77,50),(74,70),(60,78),(52,90)]
hau=[]
sc=spline(CO,10)
for k in range(6,len(sc)-8,7):
    a=sc[k-1]; b=sc[k+1]; dx,dy=b[0]-a[0],b[1]-a[1]; d=math.hypot(dx,dy); nx,ny=-dy/d,dx/d
    hau.append(l(sc[k][0]+nx*7,sc[k][1]+ny*7,sc[k][0]+nx*3,sc[k][1]+ny*3,w=1.8)); hau.append(l(sc[k][0]-nx*7,sc[k][1]-ny*7,sc[k][0]-nx*3,sc[k][1]-ny*3,w=1.8))
I("organ_colon","Colon","large intestine colon gut bowel microbiome rectum",[
 ribbon([(26,86),(20,92),(16,98)],[5,4,3],F,w=2), ribbon([(48,46),(40,56),(52,62),(44,72)],[8,8,8,8],D,w=2), ribbon(CO,[15,15,15,15,15,15,14,13,11],n=10)]+hau,vb=(100,106),colors={"fill":"#F4B0A0","detail":"#F9D9CC"})
VP=[(6,72),(20,72),(24,80),(24,96),(30,102),(36,96),(36,80),(40,70),(40,30),(44,16),(50,12),(56,16),(60,30),(60,70),(64,80),(64,96),(70,102),(76,96),(76,80),(80,72),(94,72)]
vs=spline(VP,6)
lam="M"+" L".join("%.1f %.1f"%q for q in vs)+" L94 110 L6 110Z"
nuc=[c(q[0],q[1],1.5,O,s=0) for q in vs[3:-3:4]]
I("tissue_villus_crypt","Intestinal villus and crypt","villus crypt intestinal epithelium stem cell lgr5 gut",[
 p(lam,D,s=0), curve([(46,74),(46,34),(50,24),(54,34),(54,74)],A,2.5), l(6,108,94,108,w=2.5),
 ribbon(VP,8,F,n=6,cap=False)]+nuc+[c(30,100.5,2.6,F2,w=1.2), c(70,100.5,2.6,F2,w=1.2), c(25.5,95,2.4,F2,w=1.2), c(34.5,95,2.4,F2,w=1.2), c(65.5,95,2.4,F2,w=1.2), c(74.5,95,2.4,F2,w=1.2)],vb=(100,114),colors={"fill":"#F4B8A8","fill2":"#7BC6A4"})
I("organ_kidney","Kidney","kidney renal nephrology ureter",[
 ribbon([(42,44),(26,40),(10,40)],[6,6,6],A,w=2,cap=False), ribbon([(42,54),(26,52),(10,54)],[6,6,6],F2,w=2,cap=False), ribbon([(42,60),(30,68),(26,84),(26,104)],[7,6,6,6],D,w=2,cap=False),
 p("M52 8 Q80 8 82 44 Q84 84 56 100 Q36 106 32 86 Q32 74 42 64 Q48 54 40 44 Q30 30 36 18 Q42 8 52 8Z"),
 p("M56 20 Q70 24 70 46 Q70 74 54 86",N,w=2,so=.45), p("M52 34 Q60 40 60 50 Q60 62 52 70",N,w=2,so=.45)],vb=(92,112),colors={"fill":"#B5564E","detail":"#F2D06B"})
NT=[(34,24),(44,14),(54,22),(46,32),(56,40),(48,50),(50,70),(52,92),(60,98),(66,90),(66,60),(66,40),(74,32),(84,36)]
I("tissue_nephron","Nephron","nephron glomerulus tubule loop of henle kidney filtration",[
 ribbon([(86,14),(86,104)],[10,10],D,cap=False), ribbon(NT,6.5,F,w=2,n=8,cap=False),
 curve([(6,12),(14,18),(20,24)],A,3), curve([(8,36),(14,30),(20,26)],A,3),
 c(24,26,13.5,D), scallop(24,26,8,8,7,A,w=1.8)],vb=(100,112),colors={"fill":"#F2D06B","detail":"#FBEBC8"})
I("organ_bladder","Bladder","urinary bladder urine urology",[
 ribbon([(10,6),(18,20),(26,32)],[6,6,6],F,w=2,cap=False), ribbon([(80,6),(72,20),(64,32)],[6,6,6],F,w=2,cap=False),
 p("M45 16 Q78 16 80 48 Q80 76 54 82 L54 96 L36 96 L36 82 Q10 76 10 48 Q12 16 45 16Z"),
 p("M45 24 Q71 24 72 48 Q72 70 50 76 L40 76 Q18 70 18 48 Q19 24 45 24Z",D,w=1.8), p("M18.6 54 L71.4 54 Q70 70 50 76 L40 76 Q20 70 18.6 54Z",A,s=0)],vb=(90,102),colors={"accent":"#F2D06B"})
PA=[(14,44),(30,36),(50,34),(72,30),(92,24),(108,20)]
I("organ_pancreas","Pancreas","pancreas islet insulin endocrine exocrine diabetes",[
 ribbon(PA,[30,26,20,17,13,5],n=10), curve([(16,46),(40,38),(70,32),(100,23)],D,2.5),
 p("M24 30 Q28 34 26 40",N,w=1.5,so=.5), p("M40 26 Q44 30 42 36",N,w=1.5,so=.5), p("M56 40 Q60 44 66 42",N,w=1.5,so=.5), p("M22 54 Q28 54 30 48",N,w=1.5,so=.5), p("M78 24 Q82 28 80 32",N,w=1.5,so=.5),
 c(34,46,2.5,A,s=0), c(60,30,2.5,A,s=0), c(84,29,2.2,A,s=0), c(46,34,2.2,A,s=0)],vb=(126,72),colors={"fill":"#F3D9A4","detail":"#C9A45C","accent":"#D1495B"})
I("organ_spleen","Spleen","spleen splenic splenocyte lymphoid",[
 ribbon([(52,50),(70,48)],[6,6],A,w=2,cap=False), ribbon([(52,60),(70,62)],[6,6],F2,w=2,cap=False),
 p("M40 8 Q62 12 60 40 Q56 50 56 58 Q60 86 38 92 Q14 92 12 58 Q10 16 40 8Z"), p("M24 30 Q20 50 26 70",N,D,w=3,so=.4)],vb=(84,100),colors={"fill":"#9C5A7A","detail":"#FFFFFF"})
I("organ_thymus","Thymus","thymus t cell development lymphoid",[
 scallop(34,54,17,36,11), scallop(56,54,17,36,11), p("M30 34 Q34 40 30 48",N,w=1.5,so=.5), p("M60 34 Q56 42 60 50",N,w=1.5,so=.5), p("M30 62 Q36 66 32 74",N,w=1.5,so=.5), p("M58 62 Q54 68 58 76",N,w=1.5,so=.5)],vb=(90,108),colors={"fill":"#F3C1B5"})
I("organ_lymph_node","Lymph node","lymph node germinal centre follicle immune",[
 ribbon([(18,24),(8,12)],[5,5],D,w=2,cap=False), ribbon([(40,14),(38,4)],[5,5],D,w=2,cap=False), ribbon([(66,16),(74,6)],[5,5],D,w=2,cap=False), ribbon([(66,74),(86,86)],[6,6],D,w=2,cap=False),
 p("M50 12 Q84 14 86 44 Q88 62 74 66 Q64 68 62 76 Q56 90 38 88 Q12 82 12 50 Q12 14 50 12Z"),
 p("M50 20 Q76 22 78 44 Q79 58 68 60 Q58 62 55 72 Q50 80 38 80 Q20 74 20 50 Q20 22 50 20Z",F2,w=1.8),
 c(30,40,6,A,w=1.5), c(44,29,6,A,w=1.5), c(60,31,6,A,w=1.5), c(70,45,5.5,A,w=1.5), c(28,57,6,A,w=1.5), c(38,70,5.5,A,w=1.5)],colors={"fill":"#C9B3E0","fill2":"#EFE6F7","accent":"#8E6BBF","detail":"#A8D08D"})
# ---- musculoskeletal
BONE="M22 22 Q13 8 26 8 Q30 8 30 13 Q30 8 35 8 Q47 8 39 22 L37 36 L37 94 L39 108 Q47 122 35 122 Q30 122 30 117 Q30 122 25 122 Q13 122 21 108 L23 94 L23 36Z"
I("organ_bone","Bone (long bone)","bone femur skeleton long bone osteo",[p(BONE), l(27,40,27,90,D,w=2.5)],vb=(60,130),colors={"fill":"#F6EEDD","detail":"#FFFFFF"})
import random; random.seed(7)
cells=[]
pts=[]
while len(pts)<22:
    a=random.random()*6.283; rr=random.random()**.5*24; q=(50+rr*math.cos(a),50+rr*math.sin(a))
    if all(math.hypot(q[0]-u[0],q[1]-u[1])>7.5 for u in pts): pts.append(q)
for i,q in enumerate(pts):
    if i%4==0: cells.append(c(q[0],q[1],4.2,F,w=1.3))
    elif i%4==1: cells.append(c(q[0],q[1],3,D,w=1.3))
    else: cells.append(c(q[0],q[1],2.6,F2,w=1.3))
I("tissue_bone_marrow","Bone marrow","bone marrow hematopoiesis haematopoietic stem cell niche",[c(50,50,43), c(50,50,31,A,w=2)]+cells,colors={"fill":"#F6EEDD","accent":"#E8707A","detail":"#B79AD9","fill2":"#FFFFFF"})
I("organ_joint","Joint (knee)","knee joint cartilage arthritis synovial articular",[
 p("M26 6 L50 6 L50 40 Q61 44 61 56 Q61 65 51 65 Q45 65 39 61 Q33 65 27 65 Q17 65 17 56 Q17 44 26 40Z"),
 p("M18 60 Q27 69 39 64 Q51 69 60 60",N,A,w=4.5),
 p("M18 78 Q39 73 60 78 Q62 86 51 90 L49 124 L29 124 L27 90 Q16 86 18 78Z"), p("M19 76.5 Q39 71.5 59 76.5",N,A,w=4.5),
 e(68,60,5.5,10)],vb=(80,130),colors={"fill":"#F6EEDD","accent":"#7FB7E0"})
I("tissue_skeletal_muscle","Skeletal muscle","muscle myofiber sarcomere tendon fibre",[
 ribbon([(4,42),(24,40)],[7,12],D,w=2,cap=False), ribbon([(96,40),(116,42)],[12,7],D,w=2,cap=False),
 p("M18 40 Q38 12 60 12 Q82 12 102 40 Q82 68 60 68 Q38 68 18 40Z"),
 p("M26 40 Q44 22 60 22 Q76 22 94 40",N,w=1.5,so=.45), p("M26 40 Q44 58 60 58 Q76 58 94 40",N,w=1.5,so=.45), l(24,40,96,40,w=1.5,so=.45), p("M30 31 Q46 16.5 60 17 Q74 16.5 90 31",N,w=1.5,so=.0001)],vb=(120,80),colors={"fill":"#D9646C","detail":"#F6EEDD"})
# ---- skin
I("tissue_skin","Skin section","skin epidermis dermis hypodermis section dermatology",[
 r(10,68,90,32,0,A), c(24,84,8,F2,fo=.6,w=1.5), c(42,82,9,F2,fo=.6,w=1.5), c(60,86,8,F2,fo=.6,w=1.5), c(78,82,9,F2,fo=.6,w=1.5), c(92,88,6,F2,fo=.6,w=1.5),
 r(10,22,90,48,0,D), curve([(10,60),(30,56),(50,62),(72,54),(100,60)],O,2,so=.0001),
 p("M10 12 L100 12 L100 30 Q92 40 84 30 Q76 24 68 32 Q60 42 52 30 Q44 24 36 32 Q28 42 20 30 Q14 26 10 30Z"),
 l(10,18,100,18,w=1.5,so=.5), r(10,12,90,88,0,N)],vb=(110,110),colors={"fill":"#F1C9A5","detail":"#F7B7B0","accent":"#F2D06B","fill2":"#FFFFFF"})
I("tissue_hair_follicle","Hair follicle","hair follicle bulge stem cell sebaceous gland skin",[
 r(6,30,78,82,0,D,s=0), 
 blob([(58,56),(70,54),(74,64),(66,72),(56,68)],A,w=2),
 ribbon([(44,34),(42,70),(36,96)],[13,14,18],F,w=2,cap=False), e(35,98,11,10,F,w=2), p("M30 104 Q35 94 40 104Z",F2,w=1.5),
 ribbon([(34,96),(42,66),(46,30),(54,6)],[5,5,4.5,3],F2,w=2), 
 r(6,24,35,10,0,F,w=2), r(52,24,32,10,0,F,w=2), l(6,112,84,112,w=2,so=.0001)],vb=(90,116),colors={"fill":"#F1C9A5","detail":"#FBE3DC","accent":"#F2D06B","fill2":"#7A5C48"})
# ---- vascular
I("organ_blood_vessel","Blood vessel (artery)","artery vein vessel lumen endothelium vascular",[
 p("M18 20 L98 20 A11 20 0 0 1 98 60 L18 60 A11 20 0 0 1 18 20Z"), l(24,28,84,28,D,w=3,so=.6),
 e(98,40,11,20), e(98,40,7,14.5,A,w=2), e(97,35,3,2,F2,s=0), e(100,43,3,2,F2,s=0), e(96,47,2.5,1.8,F2,s=0)],vb=(120,80),colors={"fill":"#E8707A","accent":"#8E2F3C","detail":"#FFFFFF","fill2":"#F4A6A0"})
I("tissue_capillary_bed","Capillary bed","capillary network microvasculature arteriole venule perfusion",[
 curve([(6,20),(22,24),(34,40)],A,6),
 curve([(34,40),(46,22),(66,20),(84,36)],F,3), curve([(34,40),(50,40),(68,42),(84,36)],F,3), curve([(34,40),(44,60),(66,62),(84,36)],F,3), curve([(48,23),(54,40),(50,60)],F,2.5), curve([(68,22),(66,42),(70,58)],F,2.5),
 curve([(84,36),(98,52),(114,58)],F2,6)],vb=(120,80),colors={"fill":"#A77BB5","accent":"#D1495B"})
I("organ_blood_drop","Blood drop","blood sample drop plasma serum bleed",[
 p("M35 8 Q58 40 60 60 Q60 88 35 90 Q10 88 10 60 Q12 40 35 8Z"), p("M20 60 Q20 74 30 80",N,D,w=4,so=.7)],vb=(70,98),colors={"fill":"#D1495B","detail":"#FFFFFF"})
# ---- endocrine / repro
I("organ_thyroid","Thyroid","thyroid gland endocrine hormone trachea",[
 r(41,6,18,80,5,D)]+[l(41,y,59,y,w=1.5) for y in (16,26,76)]+[
 p("M30 24 Q40 24 42 42 Q50 47 58 42 Q60 24 70 24 Q82 26 80 48 Q78 70 64 72 Q54 72 50 60 Q46 72 36 72 Q22 70 20 48 Q18 26 30 24Z"),
 p("M28 36 Q26 50 34 62",N,w=1.5,so=.4), p("M72 36 Q74 50 66 62",N,w=1.5,so=.4)],vb=(100,92),colors={"fill":"#E88F8A","detail":"#DCE6F2"})
I("organ_adrenal","Adrenal gland","adrenal gland cortex cortisol adrenaline endocrine",[
 p("M48 44 Q74 44 76 70 Q76 92 56 98 Q38 100 34 88 Q36 80 42 76 Q46 70 40 62 Q36 50 48 44Z",F,fo=.75),
 p("M30 40 Q34 14 52 10 Q62 10 66 22 Q72 34 68 42 Q56 34 44 40 Q36 44 30 40Z",A), p("M40 32 Q44 20 54 18",N,w=1.5,so=.5)],vb=(90,106),colors={"fill":"#B5564E","accent":"#F2C84B"})
I("organ_ovary","Ovary","ovary follicle oocyte ovulation corpus luteum",[
 p("M50 10 Q88 10 92 40 Q92 70 50 72 Q10 70 8 40 Q12 10 50 10Z"),
 c(34,36,12,D,w=2), c(34,36,4,F2,w=1.5), c(60,26,6,D,w=1.8), c(60,26,2,F2,s=0), c(22,54,4,D,w=1.5), c(46,58,5,D,w=1.5), c(46,58,1.6,F2,s=0), c(78,34,4,D,w=1.5),
 scallop(70,52,10,9,8,A,w=1.8)],vb=(100,82),colors={"fill":"#F4B8A8","detail":"#FBE3DC","accent":"#F2C84B","fill2":"#D1495B"})
tube=[ribbon([(38,30),(24,22),(12,24),(8,34)],[6,6,6,7],F,w=2,cap=False), e(15,43,8,5.5,A,w=2), p("M5 33 L3 39 M8 34 L8 40 M11 34 L13 39",N,w=1.8)]
I("organ_uterus","Uterus","uterus womb ovary fallopian tube reproductive female",
 tube+[mirror(tube,110),
 p("M34 28 Q55 20 76 28 Q73 56 63 70 L63 92 L47 92 L47 70 Q37 56 34 28Z"),
 p("M42 34 Q55 30 68 34 Q65 52 57.5 64 L57.5 86 L52.5 86 L52.5 64 Q45 52 42 34Z",D,w=1.8)],vb=(114,100),colors={"fill":"#F4A6A0","detail":"#D1495B","accent":"#F9E0CF"})
I("organ_testis","Testis","testis testes sperm spermatogenesis male reproductive",[
 ribbon([(56,26),(60,10),(52,4)],[5,5,5],D,w=2,cap=False),
 e(40,60,23,30), ribbon([(24,40),(40,26),(58,34),(64,56),(60,80)],[8,10,9,7,5],D,w=2),
 curve([(40,40),(34,60),(40,84)],w=1.5,so=.4), curve([(30,48),(24,62),(30,78)],w=1.5,so=.4), curve([(48,44),(46,62),(50,80)],w=1.5,so=.4)],vb=(80,102),colors={"fill":"#F4C8B0","detail":"#E88F8A"})
I("organ_placenta","Placenta","placenta umbilical cord fetal maternal pregnancy",[
 p("M8 58 Q10 28 55 26 Q100 28 102 58 Q82 74 55 74 Q28 74 8 58Z"),
 curve([(55,46),(40,42),(26,50)],F2,3), curve([(55,46),(70,40),(86,48)],F2,3), curve([(55,46),(48,56),(36,62)],A,3), curve([(55,46),(64,58),(78,62)],A,3), curve([(40,43),(34,36)],F2,2.5), curve([(70,41),(78,36)],A,2.5),
 ribbon([(55,46),(58,30),(52,18),(60,6)],[9,8,8,7],D,w=2,cap=False), l(53.5,36,60,33,w=1.5), l(51,25,57,21,w=1.5), l(53,14,59,12,w=1.5)],vb=(110,82),colors={"fill":"#A8455A","accent":"#F08A8A","detail":"#F6EEDD","fill2":"#9CC3F0"})
duct=[curve([(88,50),(70,48),(52,36),(34,30)],A,2.5), curve([(70,48),(54,54),(38,52),(24,56)],A,2.5), curve([(60,52),(52,64),(40,70)],A,2.5), curve([(60,42),(56,28),(48,20)],A,2.5), curve([(44,33),(36,40)],A,2.5), curve([(40,52),(34,44)],A,2.5), curve([(76,49),(72,62),(64,70)],A,2.5)]
buds=[c(x,y,3.6,A,w=1.3) for x,y in ((33,30),(23,56),(39,71),(47,19),(35,41),(33,43),(63,71))]
I("organ_mammary_gland","Mammary gland","mammary gland breast ductal tree fat pad lactation",[
 blob([(92,50),(80,26),(54,10),(24,18),(10,44),(18,70),(44,84),(74,78)]), c(66,34,6,D,w=1.8)]+duct+buds+[c(91,50,4,A,w=1.5)],vb=(104,92),colors={"fill":"#FBEBC8","accent":"#E57F93","detail":"#B79AD9"})
I("organ_tooth","Tooth","tooth molar dental enamel pulp",[
 p("M14 30 Q12 9 29 11 Q40 15 51 11 Q68 9 66 30 Q66 46 60 58 Q58 80 52 90 Q47 93 45 80 Q45 63 40 61 Q35 63 35 80 Q33 93 28 90 Q22 80 20 58 Q14 46 14 30Z"),
 p("M27 30 Q26 22 33 23 Q40 26 47 23 Q54 22 53 30 Q52 42 49 52 Q47 44 40 44 Q33 44 31 52 Q28 42 27 30Z",A,w=1.8), p("M20 22 Q22 16 28 16",N,D,w=2.5,so=.0001)],vb=(80,100),colors={"fill":"#FBF6EC","accent":"#F4A6A0"})
I("tissue_tumor","Tumour mass","tumor tumour cancer neoplasm xenograft mass",[
 curve([(6,30),(18,34),(28,42)],A,3.5), curve([(94,26),(82,32),(74,40)],A,3.5), curve([(10,84),(22,76),(30,68)],A,3.5), curve([(92,82),(80,74),(72,66)],A,3),
 scallop(50,52,31,28,9,bulge=.58), scallop(46,54,12,10,6,D,w=1.8,start=.4),
 c(66,40,3.5,F2,w=1.3), c(70,56,3,F2,w=1.3), c(32,38,3,F2,w=1.3), c(56,70,3.5,F2,w=1.3), c(30,62,2.6,F2,w=1.3), c(50,32,2.6,F2,w=1.3)],colors={"fill":"#B79AD9","accent":"#D1495B","detail":"#8E6BBF","fill2":"#E3D6F2"})
I("organ_torso","Body outline (torso)","torso body outline human anatomy organ placement silhouette",[
 c(50,16,11.5,F,fo=.7),
 p("M39 28 L61 28 Q62 36 74 38 Q89 40 91 54 L95 98 L82 100 L78 64 L77 124 L23 124 L22 64 L18 100 L5 98 L9 54 Q11 40 26 38 Q38 36 39 28Z",fo=.7)],vb=(100,130),colors={"fill":"#F1D2B6"})
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import more_anatomy
more_anatomy.build(L)
L.save()
