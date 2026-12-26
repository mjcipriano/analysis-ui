from gen_lab import *
# ---------- microscopes
I("lab_microscope","Light microscope","brightfield compound microscope microscopy",[
 g([r(22,21.5,26,9,2), r(17,19.5,7,13,2,A)],t="rotate(30 48 26)"),
 p("M62 84 L64 30 L78 30 Q86 58 77 84 Z"), r(44,20,36,16,4),
 p("M49 36 L65 36 L62 43 L52 43 Z"), r(54,43,6,11,1,A,w=2),
 r(32,60,40,5,1.5), l(40,58.5,60,58.5,A,w=2.5), c(72,68,5,D),
 p("M44 84 Q44 76 50 76 Q56 76 56 84 Z",D,w=2),
 p("M20 93 L20 88 Q20 84 24 84 L78 84 Q82 84 82 88 L82 93 Z")])
I("lab_inverted_microscope","Confocal / fluorescence microscope (inverted)","inverted confocal fluorescence live imaging microscope",[g([
 p("M22 74 L8 60 L14 54 L32 70 Z"), r(4,51,10,8,2,A,t="rotate(45 9 55)"),
 r(26,56,8,14),r(70,56,8,14), p("M42 70 L62 70 L58 63 L46 63 Z",D,w=2), r(48.5,56,7,7,1,A,w=2),
 r(82,12,8,58), r(42,8,48,9,3), p("M45 17 L59 17 L56 28 L48 28 Z"),
 p("M48 28 L56 28 L61 44 L43 44Z",D,fo=.45,s=0),
 p("M40 50 L40 44 L64 44 L64 50Z",A,fo=.6,w=2), r(18,50,74,6,2),
 r(12,70,82,22,4), c(84,81,3,A,s=0), l(22,81,44,81,w=2), l(52,81,62,81,w=2)],t="translate(2 0)")])
I("lab_electron_microscope","Electron microscope","tem sem cryo-em electron microscopy column",[
 r(30,6,16,12,3,A), r(27,18,22,14,2), r(24,32,28,18,2), r(28,50,20,10,2), r(21,60,34,14,2), c(38,67,4,D,w=2),
 l(55,67,62,67), c(64,67,2.5,O,s=0),
 r(64,44,28,22,2), r(67.5,47.5,21,15,1,A,fo=.4,w=1.5), l(78,66,78,74),
 r(6,74,88,10,3), r(12,84,76,30,2), l(50,84,50,114,w=2), c(44,99,1.8,O,s=0), c(56,99,1.8,O,s=0)],vb=(100,120))
# ---------- instruments
I("lab_centrifuge","Benchtop centrifuge","centrifuge spin rotor pellet",[
 p("M14 34 Q16 12 55 12 Q94 12 96 34Z",fo=.7), l(47,23,63,23,w=3),
 p("M8 40 Q8 34 14 34 L96 34 Q102 34 102 40 L102 76 Q102 82 96 82 L14 82 Q8 82 8 76Z"),
 r(16,44,32,14,2,D,w=2), l(21,51,30,51,w=2), l(35,51,43,51,w=2), c(60,51,3.5,F,w=2), c(71,51,3.5,F,w=2), c(88,58,8,A), l(88,58,88,52,w=2),
 l(16,68,48,68,w=1.5), l(16,74,48,74,w=1.5), r(16,82,12,5,1,O,s=0), r(82,82,12,5,1,O,s=0)],vb=(110,92))
holes=[e(50+21*math.cos(a*math.pi/4),50+5.6*math.sin(a*math.pi/4),2.8,1.7,O,s=0) for a in range(8)]
I("lab_microcentrifuge","Microcentrifuge","minifuge benchtop spin eppendorf centrifuge",[
 p("M20 50 L24 20 Q25 12 33 12 L67 12 Q75 12 76 20 L80 50 Z",fo=.6),
 p("M14 50 L86 50 L86 84 Q86 90 80 90 L20 90 Q14 90 14 84Z"),
 e(50,50,36,10), e(50,50,29,7.5,A,fo=.4,w=2)]+holes+[c(50,50,2.5,F,w=1.5),
 r(22,68,24,11,2,D,w=2), c(56,73.5,3,F,w=2), c(72,74,7,A), l(72,74,72,69,w=2)])
I("lab_thermocycler","Thermocycler","pcr machine thermal cycler amplification",[
 p("M36 24 L36 19 Q36 13 42 13 L58 13 Q64 13 64 19 L64 24",N,w=3),
 r(16,24,68,30,5), c(50,38,7,A), 
 p("M12 52 L88 52 L92 86 Q92 92 86 92 L14 92 Q8 92 8 86Z"),
 r(18,60,36,24,2,D,fo=.6,w=2), pl("22,79 22,66 30,66 30,77 36,77 36,71 44,71 44,66 50,66",w=2),
 c(64,66,3.2,F,w=2),c(74,66,3.2,F,w=2),c(84,66,3.2,A,w=2),c(64,78,3.2,F,w=2),c(74,78,3.2,F,w=2),c(84,78,3.2,F,w=2)])
I("lab_qpcr","qPCR machine","real-time pcr quantitative rt-qpcr lightcycler",[
 r(8,18,94,66,6), l(8,36,102,36), c(18,27,2.5,A,s=0), l(26,27,44,27,w=2),
 r(14,56,48,20,3), l(28,66,48,66,w=3),
 r(68,43,28,34,3,F2,w=2), p("M72 72 Q82 72 84 60 Q86 50 93 49",N,A,w=2.2), p("M72 72 Q86 73 88 64 Q89 58 93 57",N,D,w=2.2),
 r(16,84,12,5,1,O,s=0), r(82,84,12,5,1,O,s=0)],vb=(110,96))
bars=[]
for i,(h,col) in enumerate(((10,A),(18,D),(7,A),(14,A),(20,D),(9,D),(16,A),(12,D))):
    bars.append(r(25+i*5.1,44-h,3.2,h,0,col,s=0))
I("lab_sequencer","Sequencer","ngs illumina nanopore sequencing machine dna rna-seq",[
 r(12,8,86,80,8), r(21,17,46,30,3,F2,w=2)]+bars+[
 c(82,26,5,A), l(76,40,88,40,w=2), l(76,46,88,46,w=2),
 r(21,56,68,22,3), l(34,67,76,67,w=3.5), r(18,88,12,5,1,O,s=0), r(80,88,12,5,1,O,s=0)],vb=(110,100))
I("lab_flow_cytometer","Flow cytometer","facs cytometry sorter analyzer",[
 p("M8 20 Q8 14 14 14 L106 14 Q112 14 112 20 L112 84 Q112 90 106 90 L46 90 L46 56 L8 56 Z"),
 l(27,56,27,78,w=1.5),
 p("M20 62 L20 82 Q20 89 27 89 Q34 89 34 82 L34 62Z",fo=.7,s=0), p("M20 72 L34 72 L34 82 Q34 89 27 89 Q20 89 20 82Z",A,s=0), p("M20 62 L20 82 Q20 89 27 89 Q34 89 34 82 L34 62Z",N), 
 r(54,24,50,26,3,F2,w=2), l(58,37,100,37,A,w=2.5), l(79,37,94,29,D,w=2), l(79,37,94,45,D,w=2), c(79,37,4,D,w=1.5),
 l(56,62,84,62,w=2), l(56,70,84,70,w=2), l(56,78,84,78,w=2), c(98,70,5,A), l(16,24,38,24,w=2)],vb=(120,100))
dots=[c(30+i*8.6,y,2.3,D if (i+int(y))%3 else A,s=0) for i in range(8) for y in (70.5,77.5)]
I("lab_plate_reader","Plate reader","microplate reader absorbance fluorescence luminescence elisa",[
 p("M22 62 L98 62 L106 84 L14 84 Z"),]+dots+[
 r(10,8,100,56,6), r(66,17,34,20,2,F2,w=2), pl("70,32 76,24 82,29 88,21 95,26",s=A,w=2), c(21,20,3,D,w=1.5), l(30,20,52,20,w=2), l(18,30,52,30,w=1.5), l(22,54,98,54,w=3.5)],vb=(120,92))
I("lab_spectrophotometer","Spectrophotometer","spectrometer nanodrop absorbance od600 uv-vis",[
 r(62,14,42,24,3,A,fo=.5), l(74,24,92,24,w=3),
 r(8,32,104,46,6), r(16,40,38,22,2,F2,w=2), p("M20 54 Q26 40 32 50 Q38 60 44 46 L50 46",N,A,w=2.2),
 ]+[c(x,y,3,D if (x,y)==(96,66) else F,w=2) for x in (66,76,86,96) for y in (50,58,66)][::1]+[r(16,78,12,5,1,O,s=0), r(84,78,12,5,1,O,s=0)],vb=(120,90))
I("lab_cuvette","Cuvette","cuvette absorbance spectrophotometer sample light path",[
 r(24,12,32,84,0,F,fo=.7,s=0), r(24,42,32,54,0,A,s=0), l(6,66,22,66,D,w=5), r(24,63.5,32,5,0,D,fo=.6,s=0), l(58,66,74,66,D,w=5,so=.5),
 p("M24 12 L24 96 L56 96 L56 12",N), l(20,12,60,12), l(29,18,29,36,w=1.5,so=.5)],vb=(80,106))
I("lab_gel_tank","Gel electrophoresis tank","electrophoresis tank power supply agarose page run gel",[
 p("M18 26 Q18 8 58 8 Q112 8 112 44",N,D,w=2.5), p("M78 26 Q78 16 98 16 Q122 16 122 44",N,O,w=2.5),
 p("M8 40 L8 76 Q8 82 14 82 L82 82 Q88 82 88 76 L88 40Z",fo=.7,s=0), p("M8 50 L88 50 L88 76 Q88 82 82 82 L14 82 Q8 82 8 76Z",A,fo=.5,s=0),
 r(20,60,56,10,1,F,w=2), l(26,65,31,65,w=2),l(36,65,41,65,w=2),l(46,65,51,65,w=2),l(56,65,61,65,w=2),l(66,65,71,65,w=2),
 p("M8 40 L8 76 Q8 82 14 82 L82 82 Q88 82 88 76 L88 40",N),
 p("M5 40 L5 34 Q5 30 9 30 L87 30 Q91 30 91 34 L91 40 Z"), r(14,23,8,7,1,D,w=2), r(74,23,8,7,1,O,w=2),
 r(100,44,34,38,4), r(105,50,24,11,2,F2,w=2), l(109,55.5,118,55.5,A,w=2), c(110,71,3.5,D,w=2), c(124,71,3.5,O,s=0)],vb=(140,90))
bands=[]
lanes={0:(32,38,45,53,62,72),1:(45,),2:(45,62),3:(53,),4:(38,72),5:(62,)}
for i,ys in lanes.items():
    x=20.5+i*10.2
    bands.append(r(x,19,8,3.5,0,O,s=0,fo=.55))
    for y in ys: bands.append(r(x,y,8,3,1.5,D,s=0))
I("lab_agarose_gel","Agarose gel with bands","dna gel bands ladder electrophoresis",[r(10,8,80,84,4), r(16,14,68,72,2,A,fo=.4,w=2)]+bands)
bl=[r(14,y,9,3.5,1.5,cc,s=0) for y,cc in ((20,A),(29,A),(40,D),(52,A),(61,A))]
for i,o in enumerate((.9,.55,.25,.8)):
    bl.append(r(31+i*17,27,13,5.5,2.7,O,s=0,fo=o)); bl.append(r(31+i*17,53,13,4,2,O,s=0,fo=.75))
I("lab_blot_membrane","Western blot membrane","western blot pvdf nitrocellulose membrane protein bands immunoblot",[p("M8 10 L92 10 L102 20 L102 70 L8 70 Z",F2)]+bl,vb=(110,80))
I("lab_incubator","Incubator","co2 incubator 37 degrees cell culture",[
 r(10,8,80,90,5), r(18,13,24,8,2,D,w=2), c(72,17,2.5,A,s=0), c(81,17,2.5,O,s=0),
 r(18,27,64,64,3,A,fo=.2,w=2), l(18,48,82,48,w=2), l(18,70,82,70,w=2),
 r(26,42,16,5.5,1,F,w=1.5), r(26,36.5,16,5.5,1,F,w=1.5), r(52,40,20,8,1,D,w=1.5),
 r(30,62,20,8,1,D,w=1.5), r(58,64,16,5.5,1,F,w=1.5), r(58,58.5,16,5.5,1,F,w=1.5), r(40,82,22,8,1,D,w=1.5),
 r(16,98,12,6,1,O,s=0), r(72,98,12,6,1,O,s=0)],vb=(100,110))
I("lab_biosafety_cabinet","Biosafety cabinet","tissue culture hood laminar flow bsc sterile",[
 l(18,80,18,104,w=3), l(92,80,92,104,w=3), l(18,94,92,94,w=2),
 r(18,32,74,40,0,F,fo=.4,w=2), r(18,32,74,20,0,A,fo=.3,w=2),
 p("M36 72 L36 62 L38 60 L38 56 L44 56 L44 60 L46 62 L46 72Z",D,w=1.5), r(56,66,22,6,1,F2,w=1.5),
 r(10,6,90,26,4), l(20,14,56,14,w=2), l(20,20,56,20,w=2), c(84,17,4,A,w=2), c(72,17,2.5,O,s=0),
 r(10,32,8,40), r(92,32,8,40), r(6,72,98,8,2)],vb=(110,110))
snow=[]
for a in (0,60,120):
    snow.append(g([l(40,48,40,76,A,w=3), pl("36,52 40,56 44,52",s=A,w=2.5), pl("36,72 40,68 44,72",s=A,w=2.5)],t="rotate(%d 40 62)"%a))
I("lab_freezer","-80 °C freezer","ultra low freezer minus 80 cold storage",[
 r(12,6,56,104,5), r(18,11,24,8,2,D,w=2), c(58,15,2.5,A,s=0), r(17,24,46,82,3,F2,w=2,fo=.5)]+snow+[r(55,48,5,28,2.5,O,s=0),
 r(16,110,12,5,1,O,s=0), r(52,110,12,5,1,O,s=0)],vb=(80,120))
I("lab_ln2_dewar","Liquid nitrogen dewar","ln2 cryostorage tank nitrogen dewar",[
 p("M22 54 Q9 54 9 64 Q9 74 22 74",N,w=3), p("M68 54 Q81 54 81 64 Q81 74 68 74",N,w=3),
 p("M22 46 Q22 36 34 32 L34 24 L56 24 L56 32 Q68 36 68 46 L68 100 Q68 110 58 110 L32 110 Q22 110 22 100Z"),
 r(23.2,80,43.6,10,0,A,s=0,fo=.6), r(29,13,32,11,3,A),
 p("M64 12 Q72 10 70 4",N,A,w=2), p("M72 20 Q80 18 79 11",N,A,w=2)],vb=(90,118))
I("lab_water_bath","Water bath","waterbath 37 degrees thaw incubate heat",[
 g([r(40,6,8,26,2,F,w=2),r(38.5,4,11,5,2,D,w=2)]), g([r(55,6,8,26,2,F,w=2),r(53.5,4,11,5,2,D,w=2)]), g([r(70,6,8,26,2,F,w=2),r(68.5,4,11,5,2,D,w=2)]),
 p("M16 38 L26 22 L94 22 L104 38Z",A,fo=.55), l(34,30,44,30,F,w=1.5), l(62,33,74,33,F,w=1.5), l(80,28,88,28,F,w=1.5),
 r(10,38,100,44,5), r(18,48,30,13,2,F2,w=2), l(23,54.5,33,54.5,A,w=2), c(92,58,7,D), l(92,58,92,53,w=2), c(72,58,3,F,w=2), l(18,72,60,72,w=1.5)],vb=(120,90))
VT="M40 8 L40 34 Q40 40 45 40 Q50 40 50 34 L50 8Z"
I("lab_vortex","Vortex mixer","vortexer mix shake",[
 g([p(VT,fo=.75,s=0), p("M40 22 L50 22 L50 34 Q50 40 45 40 Q40 40 40 34Z",A,s=0), p(VT,N,w=2), r(37.5,4,15,5,2.5,w=2)],t="rotate(10 45 40)"),
 p("M24 26 Q19 32 24 38",N,A,w=2.2), p("M68 20 Q73 26 68 32",N,A,w=2.2), p("M17 22 Q10 32 17 42",N,A,w=2.2,so=.5),
 p("M30 52 L33 42 L57 42 L60 52Z",O,w=2),
 p("M18 100 L26 58 Q27 52 33 52 L57 52 Q63 52 64 58 L72 100 Q73 106 67 106 L23 106 Q17 106 18 100Z"),
 c(45,82,9,D), l(45,82,45,75,w=2.2)],vb=(90,112))
SB="M32 30 L32 68 Q32 74 38 74 L62 74 Q68 74 68 68 L68 30Z"
I("lab_stirrer","Magnetic stirrer / hot plate","hotplate stir plate stir bar heating",[
 p(SB,fo=.7,s=0), p("M32 44 L68 44 L68 68 Q68 74 62 74 L38 74 Q32 74 32 68Z",A,s=0), p("M40 44 Q50 60 60 44",F,s=0,fo=.6),
 p("M27 25 Q32 25 32 31 L32 68 Q32 74 38 74 L62 74 Q68 74 68 68 L68 31 Q68 25 73 25",N), r(43,67,14,4,2,F2,w=1.5),
 r(16,74,68,8,2,D), p("M14 82 L86 82 L90 100 Q90 105 86 105 L14 105 Q10 105 10 100Z"), c(30,93.5,5.5,A,w=2), c(70,93.5,5.5,A,w=2), l(44,93.5,56,93.5,w=2)],vb=(100,110))
I("lab_balance","Analytical balance","scale weigh weighing balance mass",[
 r(22,14,56,58,3,A,fo=.2), r(19,10,62,7,2), l(50,64,50,72), r(33,60,34,4,2,F2,w=2), p("M43 60 Q50 49 57 60Z",D,w=2),
 r(10,72,80,22,4), r(33,78,34,10,2,F2,w=2), l(38,83,48,83,w=2), l(53,83,61,83,A,w=2), c(21,83,3,F,w=2), c(79,83,3,F,w=2)])
I("lab_ph_meter","pH meter","ph probe electrode buffer measurement",[
 p("M83.5 12 Q84 4 68 6 Q46 10 40 30",N,w=2),
 r(8,30,50,58,5), r(14,37,38,20,2,F2,w=2), r(19,42,6,10,1,O,s=0), c(28.5,51,1.2,O,s=0), r(32,42,6,10,1,O,s=0), r(41,42,6,10,1,O,s=0),
 c(21,70,4,F,w=2), c(33,70,4,D,w=2), c(45,70,4,F,w=2), l(17,80,49,80,w=1.5),
 p("M64 46 L64 84 Q64 90 70 90 L96 90 Q102 90 102 84 L102 46Z",fo=.6,s=0), r(80,16,7,56,3.5,F2,w=2), r(78,10,11,9,2,D,w=2),
 p("M64 58 L102 58 L102 84 Q102 90 96 90 L70 90 Q64 90 64 84Z",A,s=0,fo=.6), c(83.5,72,3.5,A,w=1.5),
 p("M60 42 Q64 42 64 47 L64 84 Q64 90 70 90 L96 90 Q102 90 102 84 L102 47 Q102 42 106 42",N)],vb=(112,98))
I("lab_bunsen_burner","Bunsen burner","flame burner sterilise heat gas",[
 p("M40 54 Q22 40 31 24 Q36 16 40 6 Q44 16 49 24 Q58 40 40 54Z",D), p("M40 54 Q31 44 36 33 Q38 29 40 23 Q42 29 44 33 Q49 44 40 54Z",A,w=2),
 r(48,91,24,7,2), r(34,54,12,48,2), r(30,82,20,8,2,A,w=2),
 p("M16 112 L16 108 Q16 100 26 100 L54 100 Q64 100 64 108 L64 112Z")],vb=(80,118))
# ---------- small tools
I("lab_syringe","Syringe","injection syringe needle dose",[
 r(11,22,36,6), r(5,13,6,24,2),
 r(34,13,62,24,3,F,fo=.7,s=0), r(58,14,37,22,0,A,s=0), r(51,14,7,22,1,O,s=0), r(34,13,62,24,3,N), r(31,8,5,34,2)]+
 [l(x,13,x,20,w=1.5) for x in (65,73,81,89)]+[p("M96 19 L105 22 L105 28 L96 31Z"), l(105,25,134,25,w=2)],vb=(140,50))
I("lab_needle","Needle","hypodermic needle sharp injection gauge",[
 p("M34 17.5 L98 17.5 L114 23 L34 23 Z",F2,w=1.8), p("M8 9 L8 31 L24 31 L34 25 L34 15 L24 9Z",A), l(14,9,14,31,w=2), l(24,9,24,31,w=2)],vb=(120,40))
R45="rotate(-45 50 50) translate(50 50) scale(.86) translate(-50 -50)"
I("lab_scalpel","Scalpel","blade surgery dissection cut knife",[g([
 p("M60 45 L84 43 Q104 43 113 57 L60 57 Z",A,fo=.55), l(68,50,86,50,w=1.5),
 p("M-12 47 Q-12 44 -9 44 L60 45 L60 56 L-9 57 Q-12 57 -12 54Z")]+[l(x,46,x,55,w=1.5) for x in (14,20,26,32,38)],t=R45)])
I("lab_forceps","Forceps","tweezers dissection tool",[g([
 p("M-8 47 L40 37 Q64 35 112 49 L112 50.5 Q64 42 40 44 L-6 53 Z"), p("M-8 53 L40 63 Q64 65 112 51 L112 49.5 Q64 58 40 56 L-6 47Z"),
 r(-12,43.5,16,13,3,A)]+[l(x,38.5,x,42.5,w=1.5) for x in (46,51,56,61)]+[l(x,57.5,x,61.5,w=1.5) for x in (46,51,56,61)],t=R45)])
RING="M%d %d a12 12 0 1 0 24 0 a12 12 0 1 0 -24 0 Z M%d %d a6.5 6.5 0 1 0 13 0 a6.5 6.5 0 1 0 -13 0Z"
I("lab_scissors","Scissors","dissection scissors cut surgical",[
 p("M45 54 L36 12 Q35.5 6 40 10 L57 47 Z"), p("M55 54 L64 12 Q64.5 6 60 10 L43 47 Z"),
 p("M47 49 L33 66 L40 71 L54 54Z",A), p("M53 49 L67 66 L60 71 L46 54Z",A),
 p(RING%(18,80,23.5,80),A,fr="evenodd"), p(RING%(58,80,63.5,80),A,fr="evenodd"), c(50,50,3,D,w=2)])
I("lab_inoculation_loop","Inoculation loop","loop streak bacteria plate spreader",[g([
 l(46,50,95,50,w=2.2), c(102,50,7,D,w=2.2,fo=.5), r(40,46.5,9,7,1), r(-10,45,51,10,5,A)],t=R45)])
I("lab_cell_scraper","Cell scraper","scraper harvest cells lifter",[g([
 p("M72 46 L92 39 L109 39 Q112 39 112 42 L112 58 Q112 61 109 61 L92 61 L72 54Z",A), r(-10,45.5,84,9,4.5)],t=R45)])
I("lab_dropper","Dropper","pasteur pipette transfer pipette drop",[
 p("M24 37 L24 84 L28 104 L32 104 L36 84 L36 37Z",fo=.7,s=0), p("M24 62 L36 62 L36 84 L32 104 L28 104 L24 84Z",A,s=0), p("M24 37 L24 84 L28 104 L32 104 L36 84 L36 37Z",N),
 p("M21 31 Q13 7 30 7 Q47 7 39 31Z",D), r(18,30,24,8,2), p("M30 108 Q25.5 115 30 117 Q34.5 115 30 108Z",A,w=1.5)],vb=(60,122))
I("lab_mortar_pestle","Mortar and pestle","grind homogenise tissue powder",[
 r(55,2,11,48,5.5,D,t="rotate(38 60 30)"),
 p("M13 46 L87 46 Q87 80 62 86 L67 93 L33 93 L38 86 Q13 80 13 46Z"), r(8,40,84,9,4.5)])
I("lab_glove","Glove","nitrile gloves ppe hand protection",[g([
 p("M30 82 L30 26.5 a4.5 4.5 0 0 1 9 0 L39 44 L40.4 44 L40.4 18.5 a4.5 4.5 0 0 1 9 0 L49.4 44 L50.8 44 L50.8 21.5 a4.5 4.5 0 0 1 9 0 L59.8 44 L61.2 44 L61.2 30.5 a4.5 4.5 0 0 1 9 0 L70.2 54 L77.5 45.5 a4.6 4.6 0 0 1 7.2 5.8 L72 68 L70 82 Z",A),
 r(27,80,46,13,3)],t="translate(-6 -3)")])
I("lab_coat","Lab coat","white coat ppe scientist clothing",[
 p("M34 10 L22 16 L8 52 L21 58 L27 44 L27 100 L73 100 L73 44 L79 58 L92 52 L78 16 L66 10 L50 30 Z",F2),
 p("M34 10 L50 30 L41 42 L31 22Z"), p("M66 10 L50 30 L59 42 L69 22Z"), l(50,30,50,100,w=2),
 c(55,52,1.8,O,s=0), c(55,66,1.8,O,s=0), c(55,80,1.8,O,s=0), r(58,74,10,12,1,N,w=1.5), r(31,56,11,10,1,N,w=1.5), l(34.5,51,34.5,58,A,w=2.5)],vb=(100,108))
I("lab_goggles","Safety goggles","safety glasses eye protection ppe",[
 g([r(2,29,12,11,2,D), r(106,29,12,11,2,D),
 p("M20 18 Q60 10 100 18 Q112 21 112 35 Q112 56 94 56 Q78 56 68 45 Q60 38 52 45 Q42 56 26 56 Q8 56 8 35 Q8 21 20 18Z"),
 p("M23 24 Q60 17 97 24 Q106 26 106 35 Q106 50 94 50 Q81 50 73 41 Q60 30 47 41 Q39 50 26 50 Q14 50 14 35 Q14 26 23 24Z",A,fo=.45,w=2),
 p("M22 34 Q24 29 30 28",N,F,w=2.5), p("M76 31 Q80 28 86 28",N,F,w=2.5)],t="translate(3 0)")],vb=(126,70))
bio=[c(45+6.5*math.cos(math.radians(a)),70+6.5*math.sin(math.radians(a)),6.5,N,w=2.2) for a in (-90,30,150)]
I("lab_biohazard_bin","Sharps / biohazard bin","sharps container biohazard waste disposal bin",[
 r(33,10,24,10,3), p("M18 36 L72 36 L66 100 Q65.6 105 61 105 L29 105 Q24.4 105 24 100Z",D),
 p("M13 36 L13 28 Q13 20 21 20 L69 20 Q77 20 77 28 L77 36Z",A)]+bio+[c(45,70,2.6,O,s=0)],vb=(90,112))
# ---------- computing
I("lab_laptop","Laptop","computer analysis software notebook",[
 r(22,10,76,54,4), r(27.5,15.5,65,43,2,F2,w=2), r(34,42,6,11,0,A,s=0), r(44,34,6,19,0,D,s=0), r(54,38,6,15,0,A,s=0), pl("66,48 73,38 79,43 87,26",s=O,w=2),
 p("M9 66 L111 66 L105 77 Q104 79 101 79 L19 79 Q16 79 15 77Z"), l(50,72,70,72,w=2)],vb=(120,88))
I("lab_computer","Desktop computer","monitor workstation pc analysis screen",[
 p("M46 68 L64 68 L67 84 L43 84Z"), r(30,84,50,7,3.5),
 r(8,8,94,60,5), r(13.5,13.5,83,49,2,F2,w=2), l(22,24,48,24,A,w=3), l(22,33,62,33,w=2), l(22,41,54,41,w=2), l(22,49,40,49,w=2),
 r(68,36,6,18,0,D,s=0), r(77,28,6,26,0,A,s=0), r(86,42,6,12,0,D,s=0)],vb=(110,98))
srv=[]
for y in (8,40,72):
    srv+=[r(12,y,56,27,4), c(22,y+13.5,3,A,s=0), c(31,y+13.5,3,D,s=0), l(42,y+9,60,y+9,w=1.8), l(42,y+13.5,60,y+13.5,w=1.8), l(42,y+18,60,y+18,w=1.8)]
I("lab_server","Server","hpc cluster compute storage rack data",srv,vb=(80,108))
I("lab_cloud","Cloud computing","cloud storage upload download compute data",[
 p("M30 66 Q10 66 10 49 Q10 34 27 32 Q31 12 52 12 Q70 12 77 27 Q82 23 90 25 Q103 28 101 42 Q112 46 110 57 Q108 66 96 66Z"),
 p("M47 56 L47 36 M40 43 L47 36 L54 43",N,A,w=3.5), p("M71 36 L71 56 M64 49 L71 56 L78 49",N,D,w=3.5)],vb=(120,78))
# ---------- analytical / process
I("lab_mass_spectrometer","Mass spectrometer","mass spec ms lc-ms orbitrap proteomics metabolomics",[
 r(50,6,62,22,4), l(60,17,84,17,w=2), c(100,17,3.5,A,w=2),
 r(8,26,114,52,6), c(31,52,15,F2,w=2), p("M20 52 L38 44 L38 60Z",A,w=2), l(40,52,44,52,D,w=2.5),
 r(56,36,58,32,2,F2,w=2)]+[l(x,63,x,63-h,A,w=2.5) for x,h in ((63,6),(71,20),(79,11),(87,4),(95,15),(103,8))]+[
 r(16,78,12,5,1,O,s=0), r(102,78,12,5,1,O,s=0)],vb=(130,88))
I("lab_hplc","HPLC system","liquid chromatography lc uplc fplc column purification",[
 g([r(21,10,13,18,2,A,fo=.6,w=2), r(24,5,7,6,1,O,s=0)]), g([r(38.5,10,13,18,2,D,fo=.7,w=2), r(41.5,5,7,6,1,O,s=0)]), g([r(56,10,13,18,2,A,fo=.6,w=2), r(59,5,7,6,1,O,s=0)]),
 r(14,28,62,20,2), r(14,48,62,20,2), r(14,68,62,24,2), r(14,92,62,22,2),
 c(26,38,4.5,D,w=2), r(46,33,24,10,1,F2,w=1.5),
 r(20,53,34,10,1,F2,w=1.5), c(26,58,2,A,s=0), c(32,58,2,A,s=0), c(38,58,2,D,s=0), c(44,58,2,A,s=0), c(66,58,3,F,w=2),
 r(24,76,42,8,4,A,w=2), l(18,80,24,80,w=2), l(66,80,72,80,w=2),
 r(20,97,24,12,1,F2,w=1.5), p("M23 106 L28 106 L31 99 L34 106 L41 106",N,A,w=1.8), c(64,103,4.5,D,w=2)],vb=(90,120))
BR="M24 30 L24 92 Q24 108 50 108 Q76 108 76 92 L76 30Z"
I("lab_bioreactor","Bioreactor","fermenter fermentor stirred tank culture vessel",[
 l(24,98,16,114,w=3), l(76,98,84,114,w=3), l(10,114,90,114,w=3),
 p("M30 26 L30 14 Q30 8 22 8 L8 8",N,w=2.2), p("M70 26 L70 14 Q70 8 78 8 L92 8",N,w=2.2),
 p(BR,fo=.7,s=0), p("M24 50 L76 50 L76 92 Q76 108 50 108 Q24 108 24 92Z",A,s=0,fo=.7),
 l(50,30,50,90,w=2.2), r(38,86,24,5.5,1,F2,w=1.8), r(40,66,20,5.5,1,F2,w=1.8),
 c(33,96,2.2,F2,w=1),c(64,78,2.8,F2,w=1),c(67,96,2,F2,w=1),c(32,60,2.5,F2,w=1),c(60,56,1.8,F2,w=1),
 p(BR,N), r(19,24,62,7,2), r(41,6,18,18,3,D)],vb=(100,120))
I("lab_microfluidic_chip","Microfluidic chip","microfluidics lab on a chip droplet channel pdms",[
 r(6,10,108,60,5,F,fo=.75), p("M29 28 Q44 28 50 40",N,A,w=3.5), p("M29 52 Q44 52 50 40",N,D,w=3.5),
 p("M50 40 L60 40 L60 24 L71 24 L71 56 L82 56 L82 40 L92 40",N,A,w=3.5),
 c(24,28,6,A,w=2), c(24,52,6,D,w=2), c(97,40,6,F2,w=2)],vb=(120,80))
grid=[]
for y0 in (15,38):
    grid+=[r(51,y0,18,17,0,A,fo=.35,w=1.5)]+[l(51+k*6,y0,51+k*6,y0+17,w=1) for k in (1,2)]+[l(51,y0+k*5.67,69,y0+k*5.67,w=1) for k in (1,2)]
I("lab_hemocytometer","Hemocytometer","haemocytometer counting chamber cell count neubauer",[
 r(6,8,108,54,4,F,fo=.8), r(36,9.2,7,51.6,0,O,s=0,fo=.25), r(77,9.2,7,51.6,0,O,s=0,fo=.25), r(43,33,34,4,0,O,s=0,fo=.25),
 l(36,8,36,62,w=1.5), l(43,8,43,62,w=1.5), l(77,8,77,62,w=1.5), l(84,8,84,62,w=1.5)]+grid+[r(12,16,16,38,1,D,fo=.6,w=1.5)],vb=(120,70))
I("lab_timer","Timer","stopwatch countdown lab timer incubation time",[
 p("M32 14 Q32 5 40 5 Q48 5 48 14",N,w=3),
 r(12,14,56,78,8), r(19,22,42,22,3,F2,w=2), r(24,27,6,12,1,O,s=0), r(32,27,6,12,1,O,s=0), c(40.5,30,1.3,O,s=0), c(40.5,36,1.3,O,s=0), r(43,27,6,12,1,O,s=0), r(51,27,6,12,1,O,s=0),
 c(27,58,5,F,w=2), c(40,58,5,F,w=2), c(53,58,5,F,w=2), c(27,75,5,A,w=2), c(40,75,5,F,w=2), c(53,75,5,D,w=2)],vb=(80,98))
I("lab_ice_bucket","Ice bucket","ice on ice cold keep samples chilled",[
 g([r(44,10,10,30,2,F,w=2), r(42,7,14,6,2,D,w=2)],t="rotate(14 49 30)"), g([r(26,12,10,30,2,F,w=2), r(24,9,14,6,2,D,w=2)],t="rotate(-12 31 30)"),
 r(18,28,16,16,3,A,fo=.45,w=2,t="rotate(-15 26 36)"), r(36,24,17,17,3,A,fo=.45,w=2,t="rotate(10 44 32)"), r(56,26,16,16,3,A,fo=.45,w=2,t="rotate(-8 64 34)"), r(70,30,13,13,3,A,fo=.45,w=2,t="rotate(20 76 36)"),
 p("M15 46 L85 46 L78 88 Q77 94 71 94 L29 94 Q23 94 22 88Z"), r(10,40,80,9,4.5), l(26,58,30,82,w=1.5,so=.4)])
I("lab_dry_ice","Dry ice","solid co2 dry ice shipping cold",[
 p("M26 36 L40 22 L84 22 L70 36Z",fo=.6), p("M70 36 L84 22 L84 50 L70 64Z",A,fo=.35), r(26,36,44,28,1.5),
 p("M8 60 Q14 52 22 58 Q28 62 26 68",N,A,w=2.2), p("M6 72 Q18 64 30 72 Q42 80 54 72 Q66 64 78 72 Q90 80 104 72",N,A,w=2.2),
 p("M86 60 Q94 54 100 60",N,A,w=2.2), p("M34 16 Q30 10 36 6",N,A,w=2), p("M60 14 Q56 9 61 5",N,A,w=2)],vb=(110,84))
L.save()
