from common import *
import random
L=Lib("techniques.json","Techniques & data",80,{"fill":"#E6ECF4","accent":"#5B8DEF","detail":"#F2B872","outline":"#3D405B","fill2":"#E5677B"})
I=L.icon
AX=p("M14 10 L14 86 L92 86",N)
# ---------- sequencing
reads=[r(8,9,94,8,4,F)]
rows=[((10,40),(58,42)),((22,48),(76,26)),((8,30),(44,52)),((30,46),(82,20)),((14,54),(72,30)),((40,42),)]
for i,row in enumerate(rows):
    y=25+i*10.5
    for x,wd in row:
        reads.append(r(x,y,wd,6.5,3.2,A,s=0))
        if x+2<62<x+wd-6: reads.append(r(62,y,4.5,6.5,0,D if i!=2 else A,s=0))
reads+=[l(64.2,19,64.2,23,w=1.5,so=.6)]
I("tech_seq_reads","Sequencing reads pile-up","ngs reads alignment coverage variant igv pileup",reads,vb=(110,92))
pk=[]
rnd=random.Random(3)
cols=[A,D,F2,F]
for i in range(11):
    x=14+i*9.2; h=rnd.choice((20,28,36,44,50)); col=cols[rnd.randrange(4)]
    pk.append(p("M%.1f 68 C%.1f 68 %.1f %d %.1f %d C%.1f %d %.1f 68 %.1f 68"%(x-7,x-3,x-3,68-h,x,68-h,x+3,68-h,x+3,x+7),N,col,2.5))
I("tech_chromatogram","Sequencing chromatogram","sanger sequencing trace chromatogram peaks electropherogram",pk+[l(6,69,114,69,w=2.5)],vb=(120,80),colors={"fill":"#7BC6A4"})
I("tech_pcr_curve","qPCR amplification plot","amplification curve qpcr ct cq real-time pcr cycles",[
 l(14,60,92,60,w=1.5,da="4 4",so=.7),
 p("M16 80 L28 80 C44 80 46 22 64 20 L90 19",N,A,3), p("M16 80 L40 80 C56 80 58 27 76 25 L90 24",N,D,3), p("M16 80 L54 80 C68 80 72 38 90 34",N,F2,3), AX])
gl=[r(8,8,84,84,5,F)]
lanes={0:(26,32,39,47,56,66,77),1:(39,),2:(39,66),3:(47,),4:(32,77),5:(56,)}
for i,ys in lanes.items():
    x=15+i*12.2
    gl.append(r(x,14,9,3,0,A,s=0,fo=.35))
    for y in ys: gl.append(r(x,y,9,3.2,1.6,D if i==0 else A,s=0))
I("tech_gel_lanes","Gel lanes","gel image dna bands lanes electrophoresis ladder",gl,colors={"fill":"#2B2D42","accent":"#EAF1FF","detail":"#F2B872"})
wb=[r(26,12,78,26,3,F), r(26,50,78,20,3,F), l(8,25,19,25,A,w=3.5), l(8,60,19,60,D,w=3.5), l(8,14,19,14,A,w=2,so=.5), l(8,36,19,36,A,w=2,so=.5)]
for i,o in enumerate((.95,.65,.35,.12)):
    wb.append(r(32+i*17.5,20.5,13.5,8,4,O,s=0,fo=o)); wb.append(r(32+i*17.5,57,13.5,6,3,O,s=0,fo=.8))
I("tech_western_blot","Western blot bands","western blot immunoblot protein bands loading control",wb,vb=(112,82),colors={"fill":"#FFFFFF"})
# ---------- cytometry / plots
rnd=random.Random(11); dots=[]
for n,cx,cy,sd,col in ((46,36,64,8,A),(34,68,34,7,D)):
    for _ in range(n):
        x=rnd.gauss(cx,sd); y=rnd.gauss(cy,sd)
        if 18<x<90 and 12<y<82: dots.append(c(x,y,1.7,col,s=0,fo=.8))
I("tech_flow_plot","Flow-cytometry dot plot with gate","facs plot gate scatter population gating",dots+[pg("52,20 80,16 89,36 76,51 54,47",N,O,2), AX])
I("tech_histogram","Histogram peaks","histogram distribution flow fluorescence intensity peak",[
 p("M16 86 C28 86 30 28 41 28 C52 28 54 86 66 86Z",A,fo=.6,w=2), p("M40 86 C54 86 58 42 68 42 C78 42 82 86 92 86Z",D,fo=.6,w=2), AX])
rnd=random.Random(5); hm=[]
for j in range(6):
    for i in range(5):
        v=rnd.random(); up=(i<2)==(j<3)
        if rnd.random()<.15: up=not up
        hm.append(r(27+i*13.4,12+j*13,12,11.6,1.5,F2 if up else A,s=0,fo=round(.35+.65*v,2)))
hm+=[pl("24,18 16,18 16,44 24,44",w=1.5), pl("24,57 16,57 16,83 24,83",w=1.5), pl("16,31 8,31 8,70 16,70",w=1.5), l(24,31,20,31,w=1.5), pl("20,25 20,37",w=1.5), l(24,25,20,25,w=1.5), l(24,37,20,37,w=1.5), l(20,31,16,31,w=1.5),
     l(24,70,20,70,w=1.5), l(20,64,20,76,w=1.5), l(24,64,20,64,w=1.5), l(24,76,20,76,w=1.5), l(20,70,16,70,w=1.5)]
I("tech_heatmap","Heat map","heatmap expression matrix clustering dendrogram",[x for x in hm if True],colors={"accent":"#5B8DEF","fill2":"#E5677B"})
rnd=random.Random(2); vd=[]
for _ in range(90):
    x=rnd.gauss(0,1.3); y=abs(rnd.gauss(0,1))*(0.6+abs(x))*1.1
    px=53+x*11; py=82-y*13
    if not(18<px<90 and 12<py<83): continue
    sig=py<56 and abs(x)>1
    vd.append(c(px,py,1.9,(F2 if x>0 else A) if sig else O,s=0,fo=.9 if sig else .3))
I("tech_volcano","Volcano plot","volcano plot differential expression fold change p-value deg",vd+[l(14,56,92,56,w=1.3,da="3 3",so=.6), l(42,10,42,86,w=1.3,da="3 3",so=.6), l(64,10,64,86,w=1.3,da="3 3",so=.6), AX])
rnd=random.Random(9); um=[]
for cx,cy,sx,sy,col,n in ((32,30,8,6,A,24),(68,24,6,7,D,20),(72,62,8,6,F2,24),(40,64,6,6,F,18)):
    for _ in range(n): um.append(c(rnd.gauss(cx,sx),rnd.gauss(cy,sy),2,col,s=0,fo=.85))
I("tech_umap","UMAP / t-SNE clusters","umap tsne embedding clusters single cell dimensionality reduction",um+[arrow(8,92,8,78,O,1.8,4), arrow(8,92,22,92,O,1.8,4)],colors={"fill":"#7BC6A4"})
nd=[(50,48,9.5,A),(22,24,6.5,D),(80,20,7.5,F2),(84,66,6.5,D),(54,86,6.5,F),(18,68,7.5,F),(42,14,5,F)]
ed=[(0,1),(0,2),(0,3),(0,4),(0,5),(1,5),(2,3),(1,6),(6,2),(4,3)]
I("tech_network","Network graph","network graph nodes edges interaction ppi regulatory",[l(nd[a][0],nd[a][1],nd[b][0],nd[b][1],w=2,so=.75) for a,b in ed]+[c(x,y,rr,col,w=2) for x,y,rr,col in nd],colors={"fill":"#7BC6A4"})
tr=[l(8,46.5,20,46.5),l(20,24.5,20,68.5),l(20,24.5,40,24.5),l(40,14,40,35),l(40,14,78,14),l(40,35,56,35),l(56,28,56,42),l(56,28,78,28),l(56,42,78,42),
    l(20,68.5,34,68.5),l(34,58,34,79),l(34,58,78,58),l(34,79,52,79),l(52,72,52,86),l(52,72,78,72),l(52,86,78,86)]
I("tech_phylo_tree","Phylogenetic tree","phylogeny tree cladogram dendrogram evolution lineage",tr+[c(85,y,5,col,w=2) for y,col in ((14,A),(28,A),(42,A),(58,D),(72,F2),(86,F2))])
I("tech_pathway","Pathway diagram","signalling pathway boxes arrows activation inhibition cascade",[
 arrow(55,23,55,39), arrow(46,57,31,74), l(64,57,78,71.5), l(74,75.5,82,67.5,w=3),
 r(36,6,38,17,8.5,A), r(36,40,38,17,8.5,D), r(8,75,38,17,8.5,F), r(64,75,38,17,8.5,F2)],vb=(110,98),colors={"fill":"#7BC6A4"})
I("tech_bar_chart","Bar chart","bar plot chart quantification error bars statistics",[
 r(22,50,15,36,0,A,w=2), r(45,28,15,58,0,D,w=2), r(68,42,15,44,0,F2,w=2),
 l(29.5,42,29.5,56,w=2), l(26,42,33,42,w=2), l(52.5,19,52.5,35,w=2), l(49,19,56,19,w=2), l(75.5,35,75.5,48,w=2), l(72,35,79,35,w=2), AX])
I("tech_line_chart","Line chart","line plot time series growth curve trend",[
 pl("20,72 37,58 54,61 71,38 88,24",s=A,w=3), pl("20,79 37,75 54,64 71,61 88,50",s=D,w=3)]+
 [c(x,y,3.2,A,w=1.5) for x,y in ((20,72),(37,58),(54,61),(71,38),(88,24))]+[c(x,y,3.2,D,w=1.5) for x,y in ((20,79),(37,75),(54,64),(71,61),(88,50))]+[AX])
I("tech_survival_curve","Survival curve","kaplan meier survival curve km plot hazard clinical",[
 pl("14,18 32,18 32,26 48,26 48,32 66,32 66,40 90,40",s=A,w=3), pl("14,18 24,18 24,34 38,34 38,50 54,50 54,64 72,64 72,74 90,74",s=D,w=3),
 l(58,28,58,36,A,w=2), l(80,36,80,44,A,w=2), l(46,46,46,54,D,w=2), l(82,70,82,78,D,w=2), AX])
I("tech_ms_spectrum","Mass spectrum","mass spec spectrum m/z peaks proteomics ms/ms",
 [l(x,85,x,85-h,D if h==66 else A,w=3.5,cap="butt") for x,h in ((22,20),(30,46),(38,12),(48,66),(56,30),(66,16),(74,40),(84,10))]+[AX])
# ---------- imaging
I("tech_micrograph","Microscope image","micrograph fluorescence image cells field of view imaging",[
 r(8,8,84,84,5,F),
 blob([(22,24),(40,18),(50,30),(42,44),(24,42)],A,s=0,fo=.85), blob([(58,40),(80,36),(86,54),(70,62),(56,54)],A,s=0,fo=.85), blob([(20,62),(38,56),(48,70),(40,84),(22,82)],A,s=0,fo=.85), blob([(66,16),(80,14),(84,26),(72,30)],A,s=0,fo=.85),
 e(35,31,7,6,D,s=0), e(71,49,7,6,D,s=0), e(33,70,7,6.5,D,s=0), e(75,22,4.5,4,D,s=0),
 l(64,82,84,82,F2,w=3), r(8,8,84,84,5,N)],colors={"fill":"#23263A","accent":"#7BD389","detail":"#6FA8FF","fill2":"#FFFFFF"})
# ---------- cell handling
def tube(x,y,col): return [p("M%d %d L%d %d Q%d %d %d %d Q%d %d %d %d L%d %dZ"%(x-7,y,x-7,y+16,x-7,y+22,x,y+22,x+7,y+22,x+7,y+16,x+7,y),F,w=2), p("M%.1f %d L%.1f %d Q%d %d %d %d Q%d %d %.1f %dZ"%(x-5.9,y+11,x-5.9,y+16,x-6,y+21,x,y+21,x+6,y+21,x+5.9,y+16)+" ",col,s=0).replace("Z","L%.1f %dZ"%(x+5.9,y+11))]
I("tech_facs_sorting","FACS sorting","cell sorting facs droplets sorter deflection",[
 l(50,26,50,40,A,w=3), p("M38 6 L62 6 L62 16 L55 28 L45 28 L38 16Z"),
 c(50,45,3.2,A,w=1.3), c(50,55,3.2,D,w=1.3), c(50,65,3.2,F2,w=1.3), c(44,74,3.2,A,w=1.3), c(37,84,3.2,A,w=1.3), c(56,74,3.2,D,w=1.3), c(63,84,3.2,D,w=1.3), c(50,78,3.2,F2,w=1.3),
 r(24,48,7,26,2,F,w=2), r(69,48,7,26,2,F,w=2), l(13,61,20,61,w=2.2), l(80,61,87,61,w=2.2), l(83.5,57.5,83.5,64.5,w=2.2)]+tube(30,92,A)+tube(50,92,F2)+tube(70,92,D),vb=(100,120))
def helix(x0,x1,cy=56,amp=9,per=28,ph=0):
    a=[];b=[];rg=[]
    n=int((x1-x0)/1.5)
    for i in range(n+1):
        x=x0+(x1-x0)*i/n; t=2*math.pi*(x-ph)/per
        a.append("%.1f,%.1f"%(x,cy+amp*math.sin(t))); b.append("%.1f,%.1f"%(x,cy-amp*math.sin(t)))
    x=x0+1.5
    while x<x1-1:
        t=2*math.pi*(x-ph)/per; s_=math.sin(t)
        if abs(s_)>.35: rg.append(l(x,cy+amp*s_*.8,x,cy-amp*s_*.8,w=1.5,so=.55))
        x+=3.5
    return rg+[pl(" ".join(b),s=D,w=3.2), pl(" ".join(a),s=A,w=3.2)]
I("tech_crispr","CRISPR edit","crispr cas9 genome editing knockout cut dna guide rna",
 helix(6,52,58)+helix(68,114,58,ph=6)+[
 blob([(36,34),(44,16),(64,10),(84,18),(86,38),(72,48),(60,42),(48,48)],F,fo=.85),
 curve([(48,26),(60,22),(72,28),(66,36),(56,34)],F2,3), l(60,48,60,70,F2,w=3,da="1 5.5")],vb=(120,82))
I("tech_transfection","Transfection","transfection plasmid lipofection electroporation dna delivery",[
 c(80,46,36), c(88,50,15,D,w=2), c(60,36,6.5,N,A,3.5), c(88,50,5,N,A,3),
 c(18,26,7,N,A,3.5), c(18,26,12,N,F2,1.8,da="2.5 3"), c(20,66,7,N,A,3.5), c(20,66,12,N,F2,1.8,da="2.5 3"), arrow(34,46,48,42,O,2.5,5)],vb=(124,92))
def hexa(cx,cy,rr): return " ".join("%.1f,%.1f"%(cx+rr*math.cos(math.radians(60*i+30)),cy+rr*math.sin(math.radians(60*i+30))) for i in range(6))
spk=[]
for i in range(6):
    a=math.radians(60*i); spk+=[l(26+15*math.cos(a),46+15*math.sin(a),26+21*math.cos(a),46+21*math.sin(a),w=2), c(26+22*math.cos(a),46+22*math.sin(a),2.3,F2,w=1.3)]
I("tech_transduction","Viral transduction","lentivirus aav retrovirus transduction viral vector infection",spk+[
 pg(hexa(26,46,15),A), curve([(19,46),(23,41),(27,50),(33,45)],F,2.5),
 arrow(54,46,68,46,O,2.5,5), c(98,46,26), c(102,48,12,D,w=2), l(96,48,108,48,A,w=3.5)],vb=(134,92))
def mouse(F_=F,P_=F2):
    return [ribbon([(26,58),(13,63),(6,52),(9,38),(19,29)],[5.5,5,4,3,1.4],P_,w=2), e(44,69,8,3.5,P_,w=2), e(100,69,8,3.5,P_,w=2), e(100,29,9,10.5,F_), e(100,30,5,6.5,P_,s=0),
     p("M129 52 Q125 41 111 37 Q100 23 76 20 Q40 18 26 38 Q17 52 24 62 Q28 68 40 68 L104 68 Q118 67 125 60 Q130 57 129 52Z",F_), p("M96 36 Q98 26 107 27",N,w=2), c(114,46,2.2,O,s=0), c(129,52.5,2.6,P_,w=1.5)]
def syringe():
    return [r(11,22,36,6,0,F2), r(5,13,6,24,2,F2), r(34,13,62,24,3,F2,s=0), r(58,14,37,22,0,A,s=0), r(51,14,7,22,1,O,s=0), r(34,13,62,24,3,N), r(31,8,5,34,2,F2), p("M96 19 L105 22 L105 28 L96 31Z",F2), l(105,25,134,25,w=2.5)]
MC={"fill":"#ECE7E1","detail":"#F2A7A0","fill2":"#FFFFFF","accent":"#5B8DEF"}
I("tech_injection","Injection into mouse","injection ip iv sc dosing mouse syringe administration",[
 g(mouse(F,D),t="translate(4 36) scale(.8)"), g(syringe(),t="translate(112.6 15.3) rotate(135) scale(.45)")],vb=(124,102),colors=MC)
I("tech_oral_gavage","Oral gavage","gavage oral dosing po administration mouse feeding",[
 g(mouse(F,D),t="translate(2 14) scale(.8)"), g(syringe(),t="translate(168 66.5) rotate(180) scale(.42)"), c(110,56,3,F2,w=1.5)],vb=(170,80),colors=MC)
I("tech_xenograft","Tumour xenograft on mouse","xenograft tumor tumour implantation subcutaneous pdx mouse",
 mouse(F,D)[:5]+[scallop(52,25,13,10,7,A,w=2)]+mouse(F,D)[5:]+[curve([(42,31),(52,35),(62,31)],O,1.5,so=.0001)],vb=(140,80),colors={"fill":"#ECE7E1","detail":"#F2A7A0","accent":"#B79AD9"})
SC="rotate(-42 60 40) translate(60 40) scale(.62) translate(-50 -50)"
I("tech_dissection","Tissue dissection","dissection necropsy harvest tissue organ surgery",[
 r(8,40,94,52,8,F), blob([(24,64),(40,50),(64,52),(84,62),(78,80),(52,84),(30,80)],F2), curve([(40,66),(56,62),(72,68)],O,2,da="4 4"),
 g([p("M60 45 L84 43 Q104 43 113 57 L60 57 Z",A,fo=.6), p("M-12 47 Q-12 44 -9 44 L60 45 L60 56 L-9 57 Q-12 57 -12 54Z",D)],t="translate(46 4) rotate(35) scale(.55)")],vb=(110,100),colors={"fill2":"#D9646C","detail":"#DCE6F2"})
def tflask(n):
    rnd=random.Random(n)
    cells=[]
    k=0
    while k<n:
        x=rnd.uniform(56,110); y=rnd.uniform(28,62); cells.append(e(x,y,5,3,D,s=0)); k+=1
    return [p("M36 36 L50 20 Q54 16 60 16 L116 16 Q122 16 122 22 L122 68 Q122 74 116 74 L60 74 Q54 74 50 70 L36 54 Z",F,w=5), p("M58 23 L113 23 Q115 23 115 25 L115 65 Q115 67 113 67 L58 67 Q56 67 54 65 L45 54 L45 36 L54 25 Q56 23 58 23Z",A,fo=.4,s=0)]+cells+[r(22,37,14,16,0,F,w=5), r(6,33,17,24,3,D,w=5)]
I("tech_passage","Cell culture passage","passage split subculture trypsinise cells flask expand",[
 g(tflask(16),t="translate(2 28) scale(.45)"), arrow(64,42,82,28,O,2.5,5), arrow(64,52,82,66,O,2.5,5),
 g(tflask(5),t="translate(86 2) scale(.45)"), g(tflask(4),t="translate(86 54) scale(.45)")],vb=(150,98))
drop=lambda x: [c(x,45,10,F2,w=2), c(x-3,46,3.4,A,w=1.2), c(x+4,42,2.8,D,w=1.2)]
I("tech_single_cell_droplets","Single-cell droplets","droplet microfluidics 10x single cell rna-seq barcode bead encapsulation",[
 r(34,6,16,80,0,F,s=0), r(4,36,114,18,0,F,s=0), l(4,36,34,36,w=2), l(4,54,34,54,w=2), l(34,6,34,36,w=2), l(50,6,50,36,w=2), l(34,54,34,86,w=2), l(50,54,50,86,w=2), l(50,36,118,36,w=2), l(50,54,118,54,w=2),
 c(12,45,3.4,A,w=1.2), c(24,46,2.8,D,w=1.2), arrow(42,10,42,24,O,2,4), arrow(42,82,42,68,O,2,4)]+drop(64)+drop(86)+drop(107),vb=(122,92),colors={"fill2":"#FFFFFF"})
I("tech_organ_chip","Organ-on-chip","organ on a chip microphysiological system mps barrier",[
 r(6,8,108,64,6,F,fo=.8), r(18,22,84,17,0,A,fo=.45,s=0), r(18,41,84,17,0,F2,fo=.45,s=0), r(18,22,84,36,3,N,w=2), l(18,40,102,40,w=2,da="3 3")]+
 [e(x,36.5,5,2.5,D,w=1.2) for x in range(27,100,11)]+[e(x,43.5,5,2.5,F2,w=1.2) for x in range(32,96,11)]+[c(12,30.5,3.5,A,w=1.5), c(108,30.5,3.5,A,w=1.5), c(12,49.5,3.5,F2,w=1.5), c(108,49.5,3.5,F2,w=1.5)],vb=(120,80))
# ---------- structure / data
hx=[]
for i in range(4):
    x=10+i*11; hx.append(p("M%d 42 L%d 42 L%d 16 L%d 16Z"%(x+5.5,x+13.5,x+19,x+11),A,fo=.55,w=2))
for i in range(4):
    x=10+i*11; hx.append(p("M%d 16 L%d 16 L%d 42 L%.1f 42Z"%(x,x+8,x+13.5,x+5.5),A,w=2))
I("tech_protein_structure","Protein structure","protein structure ribbon helix sheet fold alphafold pdb",[
 curve([(62,29),(76,22),(90,34),(84,52),(76,62)],F2,3.5), curve([(76,62),(90,68),(90,82),(78,84)],F2,3.5), curve([(16,66),(8,60),(6,44),(12,30)],F2,3.5)]+hx+[
 pg("16,60 60,60 60,54 76,66 60,78 60,72 16,72",D,w=2), pg("78,78 34,78 34,72 18,84 34,96 34,90 78,90",D,w=2)],vb=(100,104))
I("tech_database","Database","database repository data storage sql atlas",[
 p("M12 20 L12 80 A28 10 0 0 0 68 80 L68 20Z"), p("M12 40 A28 10 0 0 0 68 40",N), p("M12 60 A28 10 0 0 0 68 60",N), e(40,20,28,10,A,fo=.6),
 c(22,38,2.2,D,s=0), c(22,58,2.2,D,s=0), c(22,78,2.2,D,s=0)],vb=(80,100))
lay=[[(18,y,A) for y in (26,50,74)],[(55,y,F) for y in (14,38,62,86)],[(92,y,D) for y in (38,62)]]
nn=[l(a[0],a[1],b[0],b[1],w=1.3,so=.5) for i in (0,1) for a in lay[i] for b in lay[i+1]]
I("tech_neural_net","AI / neural network","machine learning deep learning ai neural network model",nn+[c(x,y,7.5,col,w=2) for ly in lay for x,y,col in ly],vb=(110,100))
ck=[r(10,12,60,80,6,F2), r(27,6,26,13,4,D)]
for i,y in enumerate((38,56,74)):
    ck+=[r(18,y-5.5,11,11,2.5,F,w=2), l(36,y,60,y,w=2.5)]
    if i<2: ck.append(pl("20.5,%d 23,%d 27.5,%d"%(y,y+3,y-3.5),s=A,w=2.5))
I("tech_checklist","Checklist / protocol","protocol checklist steps method sop clipboard",ck,vb=(80,100),colors={"fill2":"#FFFFFF"})
cal=[r(10,16,80,74,6,F2), p("M10 36 L10 22 Q10 16 16 16 L84 16 Q90 16 90 22 L90 36Z",A), l(30,9,30,23,w=4), l(70,9,70,23,w=4)]
for j in range(3):
    for i in range(5):
        hi=(i,j)==(3,1)
        cal.append(r(19+i*13,44+j*14,9,9,2,D if hi else F,s=0))
I("tech_calendar","Calendar","calendar schedule day date timeline experiment plan",cal,colors={"fill2":"#FFFFFF"})
I("tech_timeline","Timeline","timeline time course schedule experimental design days",[
 arrow(8,40,124,40,O,3,7), l(20,40,20,22,w=2), l(48,40,48,58,w=2), l(76,40,76,22,w=2), l(104,40,104,58,w=2),
 r(12,10,16,12,3,A,w=2), r(40,58,16,12,3,D,w=2), r(68,10,16,12,3,F2,w=2), r(96,58,16,12,3,A,w=2),
 c(20,40,5,A,w=2), c(48,40,5,D,w=2), c(76,40,5,F2,w=2), c(104,40,5,A,w=2)],vb=(132,80))
ticks=[l(50+33*math.sin(a*math.pi/6),50-33*math.cos(a*math.pi/6),50+(37)*math.sin(a*math.pi/6),50-37*math.cos(a*math.pi/6),w=2 if a%3 else 3) for a in range(12)]
I("tech_clock","Clock / time course","clock time duration incubation time point hours",[
 c(50,50,41,F2), p("M50 50 L50 20 A30 30 0 0 1 76 65 Z",A,fo=.45,s=0)]+ticks+[l(50,50,50,22,w=3.2), l(50,50,74,64,w=3.2), c(50,50,3.5,D,w=2)],colors={"fill2":"#FFFFFF"})
I("tech_temperature","Temperature shift","temperature heat shock cold thermometer incubation shift",[
 p("M22 15 Q22 8 29 8 Q36 8 36 15 L36 68 Q44 73 44 83 Q44 97 29 97 Q14 97 14 83 Q14 73 22 68Z",F2),
 c(29,83,9,A,s=0), r(25.5,38,7,44,3.5,A,s=0), l(40,22,46,22,w=2), l(40,34,46,34,w=2), l(40,46,46,46,w=2), l(40,58,46,58,w=2),
 arrow(62,72,62,26,A,4.5,9), arrow(80,34,80,80,D,4.5,9)],vb=(96,104),colors={"accent":"#E4572E","detail":"#5B8DEF","fill2":"#FFFFFF"})
rays=[l(30+15*math.cos(a*math.pi/4),27+15*math.sin(a*math.pi/4),30+20*math.cos(a*math.pi/4),27+20*math.sin(a*math.pi/4),D,w=3) for a in range(8)]
I("tech_light_dark","Light / dark cycle","circadian light dark cycle day night photoperiod zeitgeber",rays+[
 c(30,27,10.5,D), p("M84 9 A19 19 0 1 0 104 32 A15 15 0 0 1 84 9Z",A), c(100,12,1.6,A,s=0), c(108,22,1.3,A,s=0),
 r(8,56,52,12,0,F2), r(60,56,52,12,0,O), l(60,52,60,72,w=2)],vb=(120,78),colors={"detail":"#F2C84B","accent":"#8FA3D9","fill2":"#FFFFFF"})
L.save()
