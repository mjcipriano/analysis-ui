import json, math, random, os
F="{{fill}}"; A="{{accent}}"; D="{{detail}}"; O="{{outline}}"; F2="{{fill2}}"; N="none"
import os as _os
OUT=_os.path.normpath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),"..","..","backend","analysis_ui","icons"))
PAL=dict(outline="#3D405B")
def n(v):
    if isinstance(v,str): return v
    s=("%.1f"%v).rstrip('0').rstrip('.')
    return "0" if s=="-0" else s
def el(tag, **a):
    parts=[]
    for k,v in a.items():
        if v is None: continue
        k=k.rstrip('_').replace('_','-')
        parts.append('%s="%s"'%(k,n(v)))
    return "<%s %s/>"%(tag," ".join(parts))
def _st(fill,stroke,sw,kw):
    d=dict(fill=fill)
    if stroke and stroke!=N:
        d.update(stroke=stroke, stroke_width=sw)
    d.update(kw); return d
def circ(cx,cy,r,fill=F,stroke=O,sw=2.5,**kw): return el("circle",cx=cx,cy=cy,r=r,**_st(fill,stroke,sw,kw))
def ell(cx,cy,rx,ry,fill=F,stroke=O,sw=2.5,**kw): return el("ellipse",cx=cx,cy=cy,rx=rx,ry=ry,**_st(fill,stroke,sw,kw))
def rect(x,y,w,h,rx=0,fill=F,stroke=O,sw=2.5,**kw): return el("rect",x=x,y=y,width=w,height=h,rx=rx or None,**_st(fill,stroke,sw,kw))
def path(d,fill=F,stroke=O,sw=2.5,**kw):
    kw.setdefault("stroke_linecap","round"); kw.setdefault("stroke_linejoin","round")
    if not stroke or stroke==N: kw.pop("stroke_linecap");kw.pop("stroke_linejoin")
    return el("path",d=d,**_st(fill,stroke,sw,kw))
def stroke(d,color=O,sw=2.5,**kw): return path(d,fill=N,stroke=color,sw=sw,**kw)
def line(x1,y1,x2,y2,color=O,sw=2.5,**kw):
    kw.setdefault("stroke_linecap","round")
    return el("line",x1=x1,y1=y1,x2=x2,y2=y2,stroke=color,stroke_width=sw,**kw)
def poly(pts,fill=F,stroke=O,sw=2.5,**kw):
    kw.setdefault("stroke_linejoin","round")
    return el("polygon",points=" ".join("%s,%s"%(n(x),n(y)) for x,y in pts),**_st(fill,stroke,sw,kw))
def pline(pts,color=O,sw=2.5,**kw):
    kw.setdefault("stroke_linejoin","round");kw.setdefault("stroke_linecap","round")
    return el("polyline",points=" ".join("%s,%s"%(n(x),n(y)) for x,y in pts),fill=N,stroke=color,stroke_width=sw,**kw)
def g(content,transform=None,**kw):
    a=dict(kw)
    if transform: a["transform"]=transform
    at="".join(' %s="%s"'%(k.replace('_','-'),n(v)) for k,v in a.items())
    return "<g%s>%s</g>"%(at,content)
def rot(content,deg,cx=50,cy=50): return g(content,"rotate(%s %s %s)"%(n(deg),n(cx),n(cy)))
def ring(k,content,cx=50,cy=50,start=0): return "".join(rot(content,start+360.0*i/k,cx,cy) for i in range(k))
def P(*xy): return " ".join(n(v) for v in xy)
def smooth(pts,closed=True,t=1.0):
    m=len(pts); d="M"+P(*pts[0])
    rng=range(m) if closed else range(m-1)
    for i in rng:
        p0=pts[(i-1)%m] if (closed or i>0) else pts[i]
        p1=pts[i]; p2=pts[(i+1)%m]
        p3=pts[(i+2)%m] if (closed or i+2<m) else p2
        c1=(p1[0]+(p2[0]-p0[0])/6*t, p1[1]+(p2[1]-p0[1])/6*t)
        c2=(p2[0]-(p3[0]-p1[0])/6*t, p2[1]-(p3[1]-p1[1])/6*t)
        d+=" C"+P(*c1,*c2,*p2)
    return d+("Z" if closed else "")
def pol(cx,cy,r,deg): 
    a=math.radians(deg); return (cx+r*math.cos(a), cy+r*math.sin(a))
def blobpts(cx,cy,r,k=10,jit=0.12,seed=1,ry=None):
    rnd=random.Random(seed); ry=ry or r; pts=[]
    for i in range(k):
        f=1+rnd.uniform(-jit,jit); a=360.0*i/k+rnd.uniform(-6,6)
        x,y=pol(0,0,1,a); pts.append((cx+x*r*f, cy+y*ry*f))
    return pts
def blob(cx,cy,r,k=10,jit=0.12,seed=1,ry=None,**kw): return path(smooth(blobpts(cx,cy,r,k,jit,seed,ry)),**kw)
def starpts(cx,cy,r1,r2,k,start=-90,jit=0,seed=1):
    rnd=random.Random(seed); pts=[]
    for i in range(2*k):
        r=(r1 if i%2==0 else r2)*(1+rnd.uniform(-jit,jit))
        pts.append(pol(cx,cy,r,start+180.0*i/k))
    return pts
def regpts(cx,cy,r,k,start=-90): return [pol(cx,cy,r,start+360.0*i/k) for i in range(k)]
def wave(x1,y,x2,amp,periods,steps=8):
    """sine wave path d from x1 to x2"""
    pts=[]; tot=int(periods*steps)
    for i in range(tot+1):
        x=x1+(x2-x1)*i/tot; pts.append((x, y+amp*math.sin(2*math.pi*i/steps)))
    return smooth(pts,closed=False)
def nucleus(cx,cy,r,fill=A,ry=None,nucleolus=True,sw=2.2):
    s=ell(cx,cy,r,ry or r,fill=fill,sw=sw)
    if nucleolus: s+=circ(cx+r*0.25,cy+(ry or r)*0.2,r*0.28,fill=O,stroke=None,fill_opacity=0.35)
    return s
class Lib:
    def __init__(self,category,order,fname):
        self.category=category; self.order=order; self.fname=fname; self.icons=[]
    def add(self,id,name,keywords,svg,vb=(100,100),**colors):
        cols=dict(fill="#F6D7B0",accent="#7B8CDE",detail="#81B29A",outline="#3D405B",fill2="#F2CC8F")
        cols.update(colors)
        used={k:v for k,v in cols.items() if "{{%s}}"%k in svg}
        self.icons.append(dict(id=id,name=name,keywords=keywords,viewBox="0 0 %d %d"%vb,colors=used,svg=svg))
    def save(self):
        os.makedirs(OUT,exist_ok=True)
        with open(os.path.join(OUT,self.fname),"w") as f:
            json.dump(dict(category=self.category,order=self.order,icons=self.icons),f,indent=1,ensure_ascii=False); f.write("\n")
        print(self.fname,len(self.icons))
def tubes(ds,w,fill=F,sw=2.5,**kw):
    if isinstance(ds,str): ds=[ds]
    return ("".join(stroke(d,O,w+2*sw,**kw) for d in ds), "".join(stroke(d,fill,w,**kw) for d in ds))
def scatter(cx,cy,r,k,seed=1,mind=6,avoid=(),ry=None,margin=0):
    rnd=random.Random(seed); pts=[]; tries=0; ry=ry or r
    while len(pts)<k and tries<5000:
        tries+=1
        x=rnd.uniform(-1,1); y=rnd.uniform(-1,1)
        if x*x+y*y>1: continue
        x=cx+x*(r-margin); y=cy+y*(ry-margin)
        if any(math.hypot(x-a,y-b)<c for a,b,c in avoid): continue
        if any(math.hypot(x-a,y-b)<mind for a,b in pts): continue
        pts.append((x,y))
    return pts
def dots(pts,r,fill=D,stroke=None,sw=1.5,**kw): return "".join(circ(x,y,r,fill=fill,stroke=stroke,sw=sw,**kw) for x,y in pts)
def arc(cx,cy,r,a0,a1,ry=None):
    x0,y0=pol(cx,cy,r,a0); x1,y1=pol(cx,cy,r,a1)
    if ry: 
        y0=cy+(y0-cy)*ry/r; y1=cy+(y1-cy)*ry/r
    large=1 if abs(a1-a0)>180 else 0; sweep=1 if a1>a0 else 0
    return "M%s A%s %s 0 %d %d %s"%(P(x0,y0),n(r),n(ry or r),large,sweep,P(x1,y1))
PEACH="#F6D7B0";PINK="#F4B8B0";CORAL="#E07A5F";RED="#D1495B";BLUE="#7B8CDE";VIOLET="#9A8FD6";TEAL="#81B29A";YELLOW="#F2CC8F";SKY="#A8D5E5";LILAC="#D9C8F0";CREAM="#FBEFD9";GOLD="#E9B44C";GREEN="#6FAE7B";SLATE="#3D405B";LPINK="#F9DCD4";LGREEN="#DDEBC8";LBLUE="#CFE3F5"
def mcircs(lst,fill=F,sw=2.5):
    o="".join(ell(c[0],c[1],c[2],c[3] if len(c)>3 else c[2],fill=O,stroke=O,sw=2*sw) for c in lst)
    f="".join(ell(c[0],c[1],c[2],c[3] if len(c)>3 else c[2],fill=fill,stroke=None) for c in lst)
    return o,f
def mpath(d,fill=F,sw=2.5,**kw):
    return path(d,fill=O,stroke=O,sw=2*sw,**kw), path(d,fill=fill,stroke=None,**kw)
def qpt(p0,p1,p2,t): return tuple((1-t)**2*a+2*t*(1-t)*b+t*t*c for a,b,c in zip(p0,p1,p2))
def fit(svg,s=0.92,cx=50,cy=50,dx=0,dy=0):
    return g(svg,"translate(%s %s) scale(%s)"%(n(cx*(1-s)+dx),n(cy*(1-s)+dy),"%.3g"%s))
