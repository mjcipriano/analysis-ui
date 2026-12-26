import json, os
F="{{fill}}"; A="{{accent}}"; D="{{detail}}"; O="{{outline}}"; F2="{{fill2}}"; N="none"
import os as _os
OUT=_os.path.normpath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),"..","..","..","backend","analysis_ui","icons"))
def _n(v):
    if isinstance(v,float): return ("%.2f"%v).rstrip("0").rstrip(".")
    return str(v)
def _a(f,s,w,k):
    out=' fill="%s"'%(f if f else N)
    if s:
        out+=' stroke="%s" stroke-width="%s" stroke-linecap="round" stroke-linejoin="round"'%(s,_n(w))
    m={"o":"opacity","fo":"fill-opacity","so":"stroke-opacity","da":"stroke-dasharray","t":"transform","fr":"fill-rule","cap":"stroke-linecap"}
    for kk,v in k.items():
        if kk=="cap":
            out=out.replace('stroke-linecap="round"','stroke-linecap="%s"'%v)
        else: out+=' %s="%s"'%(m[kk],_n(v))
    return out
def p(d,f=F,s=O,w=2.5,**k): return '<path d="%s"%s/>'%(" ".join(d.split()),_a(f,s,w,k))
def c(cx,cy,r,f=F,s=O,w=2.5,**k): return '<circle cx="%s" cy="%s" r="%s"%s/>'%(_n(cx),_n(cy),_n(r),_a(f,s,w,k))
def e(cx,cy,rx,ry,f=F,s=O,w=2.5,**k): return '<ellipse cx="%s" cy="%s" rx="%s" ry="%s"%s/>'%(_n(cx),_n(cy),_n(rx),_n(ry),_a(f,s,w,k))
def r(x,y,wd,h,rx=0,f=F,s=O,w=2.5,**k):
    return '<rect x="%s" y="%s" width="%s" height="%s"%s%s/>'%(_n(x),_n(y),_n(wd),_n(h),(' rx="%s"'%_n(rx)) if rx else "",_a(f,s,w,k))
def l(x1,y1,x2,y2,s=O,w=2.5,**k): return '<line x1="%s" y1="%s" x2="%s" y2="%s"%s/>'%(_n(x1),_n(y1),_n(x2),_n(y2),_a(None,s,w,k).replace(' fill="none"',''))
def pl(pts,f=N,s=O,w=2.5,**k): return '<polyline points="%s"%s/>'%(pts,_a(f,s,w,k))
def pg(pts,f=F,s=O,w=2.5,**k): return '<polygon points="%s"%s/>'%(pts,_a(f,s,w,k))
def g(items,t=None,**k):
    a=(' transform="%s"'%t) if t else ""
    if "o" in k: a+=' opacity="%s"'%k["o"]
    return '<g%s>%s</g>'%(a,"".join(items))
class Lib:
    def __init__(self,fname,category,order,colors):
        self.fname=fname; self.category=category; self.order=order; self.colors=colors; self.icons=[]
    def icon(self,id,name,kw,body,vb=(100,100),colors=None):
        svg="".join(body) if isinstance(body,(list,tuple)) else body
        import re as _re
        svg=_re.sub(r'<[a-z]+ [^<>]*stroke-opacity="0"[^<>]*/>','',svg)
        col=dict(self.colors); col.update(colors or {})
        used={k for k in col if "{{%s}}"%k in svg}
        col={k:v for k,v in col.items() if k in used}
        self.icons.append({"id":id,"name":name,"keywords":kw,"viewBox":"0 0 %d %d"%vb,"colors":col,"svg":svg})
    def save(self):
        with open(os.path.join(OUT,self.fname),"w") as fh:
            fh.write('{"category": %s, "order": %d, "icons": [\n'%(json.dumps(self.category),self.order))
            fh.write(",\n".join("  "+json.dumps(i,ensure_ascii=False) for i in self.icons))
            fh.write("\n]}\n")
        print(self.fname,len(self.icons))
import math
def _cr(p0,p1,p2,p3,t):
    return tuple(0.5*((2*p1[i])+(-p0[i]+p2[i])*t+(2*p0[i]-5*p1[i]+4*p2[i]-p3[i])*t*t+(-p0[i]+3*p1[i]-3*p2[i]+p3[i])*t**3) for i in (0,1))
def spline(pts,n=10):
    P=[pts[0]]+list(pts)+[pts[-1]]; out=[]
    for i in range(1,len(P)-2):
        for j in range(n): out.append(_cr(P[i-1],P[i],P[i+1],P[i+2],j/n))
    out.append(pts[-1]); return out
def ribbon_d(pts,wd,n=10,cap=True):
    if not isinstance(wd,(list,tuple)): wd=[wd]*len(pts)
    C=spline(pts,n); m=len(C)
    W=[]
    for k in range(m):
        u=k/n; i=min(int(u),len(wd)-2); t=u-i
        W.append((wd[i]*(1-t)+wd[i+1]*t)/2)
    Lf=[];Rt=[];ang=[]
    for k in range(m):
        a=C[max(k-1,0)]; b=C[min(k+1,m-1)]
        dx,dy=b[0]-a[0],b[1]-a[1]; d=math.hypot(dx,dy) or 1
        nx,ny=-dy/d,dx/d; ang.append(math.atan2(dy,dx))
        Lf.append((C[k][0]+nx*W[k],C[k][1]+ny*W[k])); Rt.append((C[k][0]-nx*W[k],C[k][1]-ny*W[k]))
    pts2=list(Lf)
    if cap and W[-1]>0.8:
        for j in range(1,6):
            th=ang[-1]+math.pi/2-j*math.pi/6
            pts2.append((C[-1][0]+W[-1]*math.cos(th),C[-1][1]+W[-1]*math.sin(th)))
    pts2+=Rt[::-1]
    if cap and W[0]>0.8:
        for j in range(1,6):
            th=ang[0]-math.pi/2-j*math.pi/6
            pts2.append((C[0][0]+W[0]*math.cos(th),C[0][1]+W[0]*math.sin(th)))
    return "M"+" L".join("%.1f %.1f"%q for q in pts2)+"Z"
def ribbon(pts,wd,f=F,s=O,w=2.5,n=10,cap=True,**k): return p(ribbon_d(pts,wd,n,cap),f,s,w,**k)
def curve(pts,s=O,w=2.5,n=8,**k):
    return p("M"+" L".join("%.1f %.1f"%q for q in spline(pts,n)),N,s,w,**k)
def blob(pts,f=F,s=O,w=2.5,n=8,**k):
    """closed smooth shape through points"""
    P=list(pts); m=len(P); out=[]
    for i in range(m):
        for j in range(n): out.append(_cr(P[(i-1)%m],P[i],P[(i+1)%m],P[(i+2)%m],j/n))
    return p("M"+" L".join("%.1f %.1f"%q for q in out)+"Z",f,s,w,**k)
def mirror(items,W): return g(items,t="translate(%s 0) scale(-1 1)"%W)
def scallop(cx,cy,rx,ry,n,f=F,s=O,w=2.5,bulge=.62,start=0,**k):
    P=[(cx+rx*math.cos(start+2*math.pi*i/n),cy+ry*math.sin(start+2*math.pi*i/n)) for i in range(n)]
    d="M%.1f %.1f"%P[0]
    for i in range(1,n+1):
        a=P[i-1]; b=P[i%n]; rr=math.hypot(b[0]-a[0],b[1]-a[1])*bulge
        d+=" A%.1f %.1f 0 0 1 %.1f %.1f"%(rr,rr,b[0],b[1])
    return p(d+"Z",f,s,w,**k)
def arrow(x1,y1,x2,y2,col=O,w=2.5,hs=6,**k):
    dx,dy=x2-x1,y2-y1; d=math.hypot(dx,dy); ux,uy=dx/d,dy/d
    bx,by=x2-ux*hs,y2-uy*hs
    return l(x1,y1,bx,by,col,w,**k)+pg("%.1f,%.1f %.1f,%.1f %.1f,%.1f"%(x2,y2,bx-uy*hs*.6,by+ux*hs*.6,bx+uy*hs*.6,by-ux*hs*.6),col,col,w*.6,**k)
SHIFT={"tech_transduction":(3,0),"organ_eye_section":(-5,0),"organ_pancreas":(6,0),"organ_uterus":(2,0),"organ_testis":(0,4),"organ_heart":(0,2)}
_old_icon=Lib.icon
def _icon(self,id,name,kw,body,vb=(100,100),colors=None):
    if id in SHIFT:
        body=[g(body if isinstance(body,(list,tuple)) else [body],t="translate(%s %s)"%SHIFT[id])]
    _old_icon(self,id,name,kw,body,vb,colors)
Lib.icon=_icon
