import json,glob,os,re,sys,io,colorsys
import xml.etree.ElementTree as ET
import cairosvg
from PIL import Image,ImageDraw
HERE=os.path.dirname(os.path.abspath(__file__)); D=os.path.normpath(os.path.join(HERE,"..","..","backend","analysis_ui","icons"))
MINE=["cells.json","organelles.json","molecules.json","microbes.json"]
EL={"g","path","circle","ellipse","rect","line","polyline","polygon"}
AT={"d","cx","cy","r","rx","ry","x","y","x1","y1","x2","y2","width","height","points","fill","stroke","stroke-width","stroke-linecap","stroke-linejoin","stroke-dasharray","opacity","fill-opacity","stroke-opacity","transform","fill-rule"}
def check():
    errs=[];ids={}
    for fp in sorted(glob.glob(D+"/*.json")):
        fn=os.path.basename(fp)
        try: data=json.load(open(fp))
        except Exception as e: errs.append("%s: bad json %s"%(fn,e)); continue
        if not isinstance(data,dict) or "icons" not in data: continue
        for ic in data["icons"]:
            i=ic.get("id","?")
            if i in ids: errs.append("dup id %s in %s and %s"%(i,fn,ids[i]))
            ids[i]=fn
            if fn not in MINE: continue
            e=lambda m: errs.append("%s/%s: %s"%(fn,i,m))
            if not re.fullmatch(r"[a-z][a-z0-9_]*",i): e("bad id")
            for k in("name","keywords","viewBox","colors","svg"):
                if k not in ic: e("missing "+k)
            m=re.fullmatch(r"0 0 (\d+) (\d+)",ic["viewBox"])
            if not m or not all(40<=int(v)<=200 for v in m.groups()): e("viewBox")
            cols=ic["colors"]
            if not 1<=len(cols)<=5: e("slots count")
            for k,v in cols.items():
                if k not in("fill","accent","detail","outline","fill2"): e("slot name "+k)
                if not re.fullmatch(r"#[0-9A-Fa-f]{6}",v): e("hex "+v)
            toks=set(re.findall(r"\{\{(\w+)\}\}",ic["svg"]))
            if toks-set(cols): e("unknown tokens %s"%(toks-set(cols)))
            if set(cols)-toks: e("unused slots %s"%(set(cols)-toks))
            try: root=ET.fromstring("<svg>"+ic["svg"]+"</svg>")
            except Exception as x: e("xml %s"%x); continue
            for node in root.iter():
                if node is root: continue
                if node.tag not in EL: e("element "+node.tag)
                for a,v in node.attrib.items():
                    if a not in AT: e("attr "+a)
                    if a in("fill","stroke") and not (v=="none" or re.fullmatch(r"\{\{\w+\}\}",v)): e("literal colour %s"%v)
                    if a=="stroke-width" and node.attrib.get("stroke","none")!="none" and not 0.8<=float(v)<=30: e("sw %s"%v)
    return errs
def svgdoc(ic,cols=None,bg=None):
    s=ic["svg"]
    for k,v in (cols or ic["colors"]).items(): s=s.replace("{{%s}}"%k,v)
    assert "{{" not in s
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="%s">%s</svg>'%(ic["viewBox"],s)
def png(ic,size,cols=None):
    _,_,w,h=map(float,ic["viewBox"].split()); sc=size/max(w,h)
    b=cairosvg.svg2png(bytestring=svgdoc(ic,cols).encode(),output_width=int(w*sc),output_height=int(h*sc))
    return Image.open(io.BytesIO(b)).convert("RGBA")
def recol(cols):
    out={}
    for k,v in cols.items():
        r,g_,b=[int(v[i:i+2],16)/255 for i in(1,3,5)]
        h,l,s=colorsys.rgb_to_hls(r,g_,b); h=(h+0.45)%1
        r,g_,b=colorsys.hls_to_rgb(h,l,max(s,0.5))
        out[k]="#%02X%02X%02X"%(int(r*255),int(g_*255),int(b*255))
    return out
def clipcheck(ic):
    # render with expanded viewBox and see if anything is drawn outside the original box
    _,_,w,h=map(float,ic["viewBox"].split()); pad=20
    s=svgdoc(ic).replace('viewBox="%s"'%ic["viewBox"],'viewBox="%s %s %s %s"'%(-pad,-pad,w+2*pad,h+2*pad))
    b=cairosvg.svg2png(bytestring=s.encode(),output_width=int((w+2*pad)*2),output_height=int((h+2*pad)*2))
    im=Image.open(io.BytesIO(b)).convert("RGBA"); a=im.split()[3]
    bb=a.getbbox()
    if not bb: return "empty"
    x0,y0,x1,y1=[v/2-pad for v in bb]
    msg=[]
    if x0<1 or y0<1 or x1>w-1 or y1>h-1: msg.append("CLIP bbox=%.0f,%.0f,%.0f,%.0f in %gx%g"%(x0,y0,x1,y1,w,h))
    elif min(x0,y0,w-x1,h-y1)<2.5: msg.append("tightpad bbox=%.0f,%.0f,%.0f,%.0f"%(x0,y0,x1,y1))
    if (x1-x0)<w*0.6 and (y1-y0)<h*0.6: msg.append("small")
    if abs((x0+x1)/2-w/2)>5 or abs((y0+y1)/2-h/2)>5: msg.append("offcentre bbox=%.0f,%.0f,%.0f,%.0f"%(x0,y0,x1,y1))
    return "; ".join(msg)
def sheet(icons,size,per,bg,name,cols=None,label=True,lo=0):
    lab=16 if label else 4; pad=10
    rows=(len(icons)+per-1)//per
    W=per*(size+pad)+pad; H=rows*(size+lab+pad)+pad
    im=Image.new("RGBA",(W,H),bg); dr=ImageDraw.Draw(im)
    for k,ic in enumerate(icons):
        x=pad+(k%per)*(size+pad); y=pad+(k//per)*(size+lab+pad)
        p=png(ic,size,recol(ic["colors"]) if cols=="re" else None)
        im.alpha_composite(p,(x+(size-p.width)//2,y+(size-p.height)//2))
        if label: dr.text((x,y+size+2),ic["id"][:size//6],fill=(90,90,90) if bg[0]>128 else (200,200,200))
    out=os.path.join(HERE,name); im.convert("RGB").save(out); return out
if __name__=="__main__":
    files=sys.argv[1:] or MINE
    errs=check(); print("CHECK:", "OK" if not errs else "\n".join(errs))
    for fn in files:
        fp=os.path.join(D,fn)
        if not os.path.exists(fp): continue
        icons=json.load(open(fp))["icons"]; b=fn[:-5]
        for ic in icons:
            m=clipcheck(ic)
            if m: print(" ",ic["id"],m)
        n=24
        for j in range(0,len(icons),n):
            print(sheet(icons[j:j+n],190,6,(255,255,255,255),"%s_%d.png"%(b,j//n)))
        sheet(icons,96,10,(30,32,44,255),b+"_dark.png")
        sheet(icons,48,16,(255,255,255,255),b+"_48.png",label=False)
        sheet(icons,96,10,(255,255,255,255),b+"_recol.png",cols="re")
