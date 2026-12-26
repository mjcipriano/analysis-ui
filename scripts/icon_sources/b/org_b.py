from gen_org import *
legs4=lambda xs,y,h,wd=9,f=F: [r(x,y,wd,h,wd/2.0,f) for x in xs]
# ---------------- mammals
I("org_rabbit","Rabbit","oryctolagus rabbit antibody production animal",[
 e(82,22,5.5,17,F,t="rotate(-14 82 22)"), e(82,23,2.6,12,A,s=0,t="rotate(-14 82 23)"), e(94,22,5.5,17,F,t="rotate(12 94 22)"), e(94,23,2.6,12,A,s=0,t="rotate(12 94 23)"),
 c(16,70,8,F2),
 p("M14 66 Q14 40 46 38 Q72 38 82 56 Q90 72 84 88 L30 88 Q14 86 14 66Z"),
 p("M30 88 Q26 70 44 66 Q60 64 62 80",N), e(48,89,20,5.5), e(84,89,9,4.5),
 c(92,50,15), eye(98,47,2.4), c(106.5,52,2,A,w=1.5), l(100,56,112,58,w=1), l(100,58,110,63,w=1)],vb=(120,100),colors={"fill":"#F3EEE8"})
I("org_pig","Pig","sus scrofa swine minipig large animal model",
 legs4((30,44,74,88),60,26)+[
 p("M20 40 Q10 38 12 31 Q15 26 18 31 Q19 35 14 36",N,A,w=2.5),
 p("M18 50 Q18 24 50 22 L80 22 Q100 22 106 34 L116 40 Q121 43 121 50 L121 54 Q121 60 114 60 L106 60 Q102 76 80 76 L46 76 Q18 76 18 50Z"),
 p("M88 24 L92 10 L104 22Z",A,w=2.2), e(119,50,4.5,8,A,w=2), c(119,47,1.1,O,s=0), c(119,53,1.1,O,s=0), eye(104,40)],vb=(132,92),colors={"fill":"#F7CDD0","accent":"#EE9CA7"})
I("org_dog","Dog","canis beagle canine large animal model",
 legs4((25,40,80,95),58,34,11)+[
 ribbon([(26,44),(14,34),(11,18)],[9,7,3.5]),
 p("M21 48 Q21 34 34 34 L80 34 L90 15 Q92 8 102 8 L112 8 Q119 8 121 14 L130 19 Q134 26 129 30 L114 33 L109 46 Q107 50 107 58 L107 60 Q107 73 92 73 L36 73 Q21 73 21 60Z"),
 p("M38 35.2 Q58 46 74 35.2Z",D,s=0), p("M96 10 Q88 12 89 25 Q90 36 98 36 Q103 28 103 12Z",D,w=2.2), eye(112,17,2.2), c(130.5,23,2.8,O,s=0), l(89,31,105,41,A,w=3.5)],vb=(140,100),colors={"fill":"#F3E3C8","accent":"#5B8DEF","detail":"#A8713F"})
I("org_cat","Cat","felis catus feline cat animal",[
 ribbon([(64,92),(84,94),(92,80),(86,66)],[8,8,7,5]),
 p("M34 98 Q25 98 28 80 Q31 56 44 48 L58 48 Q71 56 74 80 Q77 98 68 98Z"),
 l(45,78,45,97,w=2), l(57,78,57,97,w=2),
 p("M29 22 L31 6 L44 15 Q51 13 58 15 L71 6 L73 22 Q79 32 74 42 Q68 54 51 54 Q34 54 28 42 Q23 32 29 22Z"),
 p("M33 18 L34 11 L40 16Z",A,s=0), p("M69 18 L68 11 L62 16Z",A,s=0),
 l(46,17,46,23,D,w=2.5), l(51,16,51,23,D,w=2.5), l(56,17,56,23,D,w=2.5),
 e(41,33,3,3.8,O,s=0), e(61,33,3,3.8,O,s=0), p("M48.5 40 L53.5 40 L51 43Z",A,w=1.5), p("M46 46 Q51 49 56 46",N,w=1.5),
 l(34,40,22,38,w=1), l(34,43,23,45,w=1), l(68,40,80,38,w=1), l(68,43,79,45,w=1)],vb=(102,106),colors={"fill":"#F0C08A","detail":"#C98A4B"})
I("org_sheep","Sheep","ovis aries sheep lamb large animal model",
 legs4((34,46,70,82),62,28,6.5,D)+[
 c(20,44,6), scallop(58,46,37,24,13),
 e(86,30,7,3.6,D,w=2,t="rotate(-25 86 30)"),
 p("M92 26 Q104 24 108 34 L110 48 Q110 56 102 56 Q94 56 92 48Z",D), scallop(98,25,8,5.5,7,w=2), c(103,40,1.6,F2,s=0)],vb=(122,98),colors={"fill":"#FAF6EE","detail":"#6B5B53"})
I("org_cow","Cow","bos taurus cattle bovine calf serum",
 legs4((28,42,84,96),58,34)+[r(x,86.5,9,5.5,2,O,s=0) for x in (28,42,84,96)]+[
 ribbon([(18,40),(12,52),(11,64)],[3,3,3],O,s=0), e(11,68,3.2,5.5,D,w=2),
 p("M52 64 Q54 80 66 78 Q74 78 74 64Z",A,w=2.2),
 r(16,28,94,42,17), p("M40 29.5 Q58 28 62 36 Q62 50 48 52 Q34 50 34 40 Q34 32 40 29.5Z",D,s=0), p("M78 44 Q88 40 96 48 Q100 60 90 68.5 L76 68.5 Q70 56 78 44Z",D,s=0), r(16,28,94,42,17,N),
 p("M108 20 Q104 12 108 6",N,w=3), p("M124 20 Q128 12 124 6",N,w=3),
 e(102,26,7,4,F,w=2,t="rotate(-20 102 26)"), e(130,26,7,4,F,w=2,t="rotate(20 130 26)"),
 r(105,17,22,36,9), r(103.5,41,25,14,7,A), c(111,48,1.4,O,s=0), c(121,48,1.4,O,s=0), eye(111,31,2), eye(121,31,2)],vb=(142,98),colors={"fill":"#FBF7F0","detail":"#5A4E4A"})
I("org_macaque","Non-human primate (macaque)","monkey rhesus macaque nhp primate",[
 c(17,50,10,F), c(17,50,5,A,s=0), c(83,50,10,F), c(83,50,5,A,s=0),
 p("M50 10 Q80 10 82 44 Q84 72 66 86 Q58 92 50 92 Q42 92 34 86 Q16 72 18 44 Q20 10 50 10Z"),
 p("M50 34 Q58 24 68 30 Q76 38 72 52 Q76 66 66 78 Q58 86 50 86 Q42 86 34 78 Q24 66 28 52 Q24 38 32 30 Q42 24 50 34Z",A,w=2),
 eye(40,46,3), eye(60,46,3), c(47,62,1.3,O,s=0), c(53,62,1.3,O,s=0), p("M40 72 Q50 78 60 72",N,w=2), p("M36 12 Q50 20 64 12",N,w=1.5,so=.4)],colors={"fill":"#B08968","accent":"#F1D2B6"})
# ---------------- people
HUM="M20 30 L40 30 Q50 30 50 40 L50 72 Q50 76.5 46.5 76.5 Q43 76.5 43 72 L43 47 L41 47 L41 120 Q41 125 36.3 125 Q31.6 125 31.6 120 L31.6 82 L28.4 82 L28.4 120 Q28.4 125 23.7 125 Q19 125 19 120 L19 47 L17 47 L17 72 Q17 76.5 13.5 76.5 Q10 76.5 10 72 L10 40 Q10 30 20 30Z"
I("org_human","Human figure","person adult human subject participant patient donor",[c(30,15,10.5), p(HUM)],vb=(60,130),colors={"fill":"#9DB4D6"})
FEM="M22 30 L38 30 Q45 30 47 37 L54 66 Q55 70 51.6 71 Q48.2 72 47 68 L42 50 L41 52 L50 94 L40.5 94 L40.5 120 Q40.5 125 36.2 125 Q32 125 32 120 L32 94 L28 94 L28 120 Q28 125 23.8 125 Q19.5 125 19.5 120 L19.5 94 L10 94 L19 52 L18 50 L13 68 Q11.8 72 8.4 71 Q5 70 6 66 L13 37 Q15 30 22 30Z"
I("org_human_female","Human (female)","woman female person human subject",[g([
 p("M18 18 Q16 2 30 3 Q44 2 42 18 L43 26 L17 26Z",D), c(30,16,9.5), p(FEM,A)],t="translate(0 1)")],vb=(60,130),colors={"fill":"#F1D2B6","accent":"#E58FA3","detail":"#7A5C48"})
MAL="M18 30 L42 30 Q52 30 52 40 L52 72 Q52 76.5 48.5 76.5 Q45 76.5 45 72 L45 47 L43 47 L41 76 L41 120 Q41 125 36.3 125 Q31.6 125 31.6 120 L31.6 82 L28.4 82 L28.4 120 Q28.4 125 23.7 125 Q19 125 19 120 L19 76 L17 47 L15 47 L15 72 Q15 76.5 11.5 76.5 Q8 76.5 8 72 L8 40 Q8 30 18 30Z"
I("org_human_male","Human (male)","man male person human subject",[
 c(30,16,9.5), p("M20.5 15 Q19 4 30 4 Q41 4 39.5 15 Q34 10 28 11 Q23 11 20.5 15Z",D,w=2), p(MAL,A)],vb=(60,130),colors={"fill":"#F1D2B6","accent":"#6C8FD6","detail":"#7A5C48"})
CH="M21 34 L39 34 Q47 34 47 42 L47 62 Q47 66 44 66 Q41 66 41 62 L41 48 L39.5 48 L39.5 90 Q39.5 94 35.6 94 Q31.6 94 31.6 90 L31.6 68 L28.4 68 L28.4 90 Q28.4 94 24.4 94 Q20.5 94 20.5 90 L20.5 48 L19 48 L19 62 Q19 66 16 66 Q13 66 13 62 L13 42 Q13 34 21 34Z"
I("org_child","Child","kid paediatric pediatric infant human young",[c(30,18,12.5), p(CH,A)],vb=(60,100),colors={"fill":"#F1D2B6","accent":"#7BC6A4"})
I("org_pregnant","Pregnant figure","pregnancy maternal gestation fetus woman",[g([
 p("M20 18 Q18 3 31 3 Q43 4 41 16 L38 26 L20 26Z",D), c(31,16,9.5),
 p("M22 36 Q24 29 31 29 Q37 29 39 36 Q53 44 53 60 Q53 74 43 78 L47 100 L39 100 L39 120 Q39 125 34.5 125 Q30 125 30 120 L30 100 L17 100 L23 64 Z",A),
 c(42,61,7.5,F2,fo=.55,w=1.8), p("M30 38 Q27 52 36 59",N,w=2.2)],t="translate(0 1)")],vb=(60,130),colors={"fill":"#F1D2B6","accent":"#E58FA3","detail":"#7A5C48"})
def bust(x,y,col): return [p("M%d %d Q%d %d %d %d Q%d %d %d %d Z"%(x-16,y+36,x-16,y+12,x,y+12,x+16,y+12,x+16,y+36),col), c(x,y,9.5,col)]
I("org_cohort","Group of people (cohort)","cohort population group people participants patients",
 bust(30,22,F)+bust(65,20,A)+bust(100,22,D)+bust(47,44,A)+bust(83,44,F),vb=(130,86),colors={"fill":"#9DB4D6","accent":"#F2B872","detail":"#7BC6A4"})
I("org_patient_bed","Patient in bed","hospital patient clinical inpatient bed",[
 l(112,10,112,64,w=2.5), l(104,10,120,10,w=2.5), p("M106 14 L118 14 L118 28 Q118 32 112 32 Q106 32 106 28Z",D,w=2), curve([(112,32),(110,44),(96,50)],w=1.5),
 l(10,30,10,82,w=3.5), l(124,56,124,82,w=3.5),
 r(16,46,22,10,5,F2), c(34,40,9),
 p("M42 44 Q46 36 58 36 L104 40 Q114 42 114 52 L114 58 L42 58Z",A),
 r(10,58,114,11,3), l(18,69,18,82,w=3), l(116,69,116,82,w=3)],vb=(134,90),colors={"fill":"#DCE6F2","accent":"#8FB4E8","detail":"#F2B872"})
I("org_researcher","Researcher","scientist lab worker investigator technician",[g([
 r(20.5,84,9,40,4.5,A), r(31.5,84,9,40,4.5,A),
 p("M21 30 L41 30 Q51 30 51 40 L51 70 Q51 74.5 47.5 74.5 Q44 74.5 44 70 L44 47 L42 47 L43 96 L18 96 L19 47 L18 47 L18 70 Q18 74.5 14.5 74.5 Q11 74.5 11 70 L11 40 Q11 30 21 30Z",F2),
 p("M26 30 L31 42 L36 30",N,w=2), l(31,42,31,96,w=1.5), c(34,56,1.2,O,s=0), c(34,70,1.2,O,s=0),
 p("M21 13 Q20 3 31 3 Q42 3 41 13 Q35 9 29 10 Q24 10 21 13Z",D,w=2), c(31,16,9.5), r(23,13,16,5.5,2.5,A,fo=.5,w=1.5),
 p("M52 56 L52 62 L46 74 Q45 77 48 77 L60 77 Q63 77 62 74 L56 62 L56 56Z",F2,w=1.8), p("M48.5 69 L59.5 69 L62 74 Q63 77 60 77 L48 77 Q45 77 46 74Z",D,s=0)],t="translate(0 1)")],vb=(70,130),colors={"fill":"#F1D2B6","accent":"#6C8FD6","detail":"#7A5C48"})
# ---------------- plants
GREEN={"fill":"#A8D08D","accent":"#5E9F5B","detail":"#B08968","fill2":"#FFFFFF"}
def leaf(x,y,ang,ln,wd,f=F,w=2,vein=True):
    it=[p("M0 0 Q%.1f %.1f %.1f 0 Q%.1f %.1f 0 0Z"%(ln*.45,-wd,ln,ln*.45,wd),f,w=w)]
    if vein: it.append(l(0,0,ln*.8,0,w=1,so=.5))
    return g(it,t="translate(%s %s) rotate(%s)"%(x,y,ang))
ros=[leaf(50,96,a,ln,wd) for a,ln,wd in ((-172,38,9),(-8,38,9),(-150,30,8),(-30,30,8),(-128,22,7),(-52,22,7),(175,24,6),(5,24,6))]
I("org_arabidopsis","Arabidopsis plant","arabidopsis thaliana plant rosette thale cress",
 [curve([(50,96),(49,60),(52,14)],A,2.5), curve([(50,62),(60,50),(64,38)],A,2), curve([(50,74),(38,62),(34,52)],A,2)]+
 [l(51,44,60,36,A,w=2), l(51,34,43,26,A,w=2), l(51,52,42,46,A,w=2), l(60,50,70,48,A,w=2), l(38,62,30,62,A,w=2)]+ros+[leaf(50,80,-140,12,4,vein=False), leaf(50,70,-30,10,3.5,vein=False)]+
 [c(x,y,3.2,F2,w=1.5) for x,y in ((52,13),(46,17),(58,17),(64,37),(34,51))]+[r(22,98,56,8,4,D)],vb=(100,112),colors=GREEN)
I("org_leaf","Leaf (tobacco)","nicotiana benthamiana tobacco leaf infiltration plant",[
 ribbon([(45,96),(45,112)],[5,4],A,w=2),
 p("M45 8 Q78 30 76 66 Q72 96 45 100 Q18 96 14 66 Q12 30 45 8Z"),
 e(58,62,10,13,D,fo=.55,w=1.5,da="3 3"),
 l(45,14,45,98,w=2), curve([(45,34),(56,28),(64,30)],w=1.5), curve([(45,34),(34,28),(26,30)],w=1.5), curve([(45,54),(58,46),(72,50)],w=1.5), curve([(45,54),(32,46),(18,50)],w=1.5), curve([(45,74),(58,68),(72,74)],w=1.5), curve([(45,74),(32,68),(18,74)],w=1.5)],vb=(90,120),colors={"fill":"#A8D08D","accent":"#5E9F5B","detail":"#F2D06B"})
I("org_seedling","Seedling","sprout germination seedling cotyledon root plant",[
 curve([(40,56),(40,74),(38,94)],D,2.5), curve([(40,66),(30,74),(24,84)],D,2), curve([(40,72),(50,80),(56,90)],D,2), curve([(39,82),(32,88),(30,94)],D,1.8),
 l(8,56,72,56,w=2.5,da="1 6"),
 curve([(40,56),(41,40),(40,28)],A,3.5),
 p("M40 28 Q20 30 12 14 Q32 6 40 28Z"), p("M40 28 Q60 30 68 14 Q48 6 40 28Z"), l(40,28,20,17,w=1,so=.5), l(40,28,60,17,w=1,so=.5)],vb=(80,100),colors=GREEN)
I("org_maize","Maize","corn zea mays crop plant cereal",[
 curve([(45,22),(38,10),(32,8)],D,2), curve([(45,22),(45,8),(45,5)],D,2), curve([(45,22),(52,10),(58,8)],D,2),
 ribbon([(45,124),(45,22)],[6,3.5],A,w=2),
 ribbon([(45,100),(22,84),(8,98)],[2,9,1],cap=False,w=2), ribbon([(45,84),(70,64),(84,80)],[2,9,1],cap=False,w=2), ribbon([(45,60),(22,42),(10,54)],[2,8,1],cap=False,w=2), ribbon([(45,44),(64,26),(76,36)],[2,7,1],cap=False,w=2),
 e(57,84,6.5,15,D,w=2,t="rotate(18 57 84)"), p("M50 98 Q44 84 54 72 Q52 86 58 98Z",F,w=2), curve([(54,70),(56,62),(62,60)],D,1.5),
 r(22,122,46,7,3.5,F2)],vb=(92,134),colors={"fill":"#A8D08D","accent":"#5E9F5B","detail":"#F2C84B","fill2":"#B08968"})
def panicle(pts):
    it=[curve(pts,A,2)]
    sp=spline(pts,6)
    for q in sp[len(sp)//2::2]: it.append(e(q[0],q[1]+3,2.2,3.6,D,w=1.2))
    return it
I("org_rice","Rice plant","oryza sativa rice crop cereal plant",
 [ribbon([(45,120),(30,70),(10,40)],[4,5,1],cap=False,w=2), ribbon([(45,120),(60,70),(82,44)],[4,5,1],cap=False,w=2), ribbon([(45,120),(40,60),(30,20)],[4,5,1],cap=False,w=2), ribbon([(45,120),(52,60),(62,22)],[4,5,1],cap=False,w=2)]+
 panicle([(45,120),(45,50),(52,18),(68,14),(78,30)])+panicle([(45,120),(44,56),(36,26),(20,22),(12,36)])+[r(20,118,50,8,4,F2)],vb=(92,132),colors={"fill":"#A8D08D","accent":"#5E9F5B","detail":"#E9C46A","fill2":"#B08968"})
I("org_tree","Tree","tree woody plant poplar forest",[
 p("M43 112 L45 70 L34 56 L39 53 L48 62 L49 50 L55 50 L55 64 L64 54 L68 58 L57 72 L59 112Z",D),
 scallop(50,40,36,30,11), p("M34 44 Q38 52 46 50",N,w=1.5,so=.4), p("M58 30 Q64 34 70 30",N,w=1.5,so=.4), r(24,110,52,7,3.5,A)],vb=(100,122),colors={"fill":"#A8D08D","accent":"#5E9F5B","detail":"#B08968"})
L.save()
