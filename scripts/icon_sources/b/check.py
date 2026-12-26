import json, os, re, sys, glob, io
import xml.etree.ElementTree as ET
import cairosvg
from PIL import Image, ImageDraw
import os as _os
OUT=_os.path.normpath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),"..","..","..","backend","analysis_ui","icons"))
HERE=os.path.dirname(os.path.abspath(__file__))
MINE={"lab_equipment.json":36,"organisms.json":22,"anatomy.json":24,"techniques.json":22}
EL={"g","path","circle","ellipse","rect","line","polyline","polygon"}
AT={"d","cx","cy","r","rx","ry","x","y","x1","y1","x2","y2","width","height","points","fill","stroke","stroke-width","stroke-linecap","stroke-linejoin","stroke-dasharray","opacity","fill-opacity","stroke-opacity","transform","fill-rule"}
def wrap(ic,colors,size):
    svg=ic["svg"]
    for k,v in colors.items(): svg=svg.replace("{{%s}}"%k,v)
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="%s">%s</svg>'%(ic["viewBox"],svg)
def render(ic,colors,size):
    png=cairosvg.svg2png(bytestring=wrap(ic,colors,size).encode(),output_width=size*3 if False else None,output_height=None,parent_width=size,parent_height=size,scale=1)
    im=Image.open(io.BytesIO(png)).convert("RGBA")
    return im
def check():
    errs=[]; ids={}
    for fn in sorted(glob.glob(os.path.join(OUT,"*.json"))):
        b=os.path.basename(fn)
        try: data=json.load(open(fn))
        except Exception as ex: errs.append("%s invalid json %s"%(b,ex)); continue
        if not isinstance(data,dict) or "icons" not in data: continue
        for ic in data["icons"]:
            i=ic.get("id")
            if i in ids: errs.append("dup id %s in %s and %s"%(i,b,ids[i]))
            ids[i]=b
        if b not in MINE: continue
        if len(data["icons"])<MINE[b]: errs.append("%s too few icons %d"%(b,len(data["icons"])))
        for ic in data["icons"]:
            i=ic["id"]
            if set(ic)!={"id","name","keywords","viewBox","colors","svg"}: errs.append(i+" keys")
            if not re.fullmatch(r"[a-z][a-z0-9_]*",i): errs.append(i+" bad id")
            m=re.fullmatch(r"0 0 (\d+) (\d+)",ic["viewBox"])
            if not m or not all(40<=int(v)<=200 for v in m.groups()): errs.append(i+" viewBox")
            col=ic["colors"]
            if not 1<=len(col)<=5: errs.append(i+" n colors")
            for k,v in col.items():
                if not re.fullmatch(r"#[0-9A-Fa-f]{6}",v): errs.append(i+" bad hex")
            toks=set(re.findall(r"\{\{(\w+)\}\}",ic["svg"]))
            if toks-set(col): errs.append(i+" unknown tokens %s"%(toks-set(col)))
            if set(col)-toks: errs.append(i+" unused slots %s"%(set(col)-toks))
            if "<svg" in ic["svg"] or "<?xml" in ic["svg"]: errs.append(i+" wrapper")
            try: root=ET.fromstring("<svg>"+ic["svg"]+"</svg>")
            except Exception as ex: errs.append(i+" xml %s"%ex); continue
            for el in root.iter():
                if el is root: continue
                if el.tag not in EL: errs.append(i+" element "+el.tag)
                for a,v in el.attrib.items():
                    if a not in AT: errs.append(i+" attr "+a)
                    if a in("fill","stroke") and v!="none" and not re.fullmatch(r"\{\{\w+\}\}",v): errs.append(i+" literal colour "+v)
                    if a not in("fill","stroke") and "{{" in v: errs.append(i+" token in "+a)
                    if a=="stroke-width" and not 0.5<=float(v)<=8: errs.append(i+" sw "+v)
            # clipping check: render with padding and compare
            W,H=map(int,m.groups())
            big=dict(ic); big["viewBox"]="-20 -20 %d %d"%(W+40,H+40)
            sc=4
            png=cairosvg.svg2png(bytestring=wrap(big,col,0).encode(),output_width=(W+40)*sc,output_height=(H+40)*sc)
            im=Image.open(io.BytesIO(png)).convert("RGBA"); bb=im.getchannel("A").point(lambda v:255 if v>24 else 0).getbbox()
            if bb is None: errs.append(i+" empty"); continue
            x0,y0,x1,y1=[v/sc-20 for v in bb]
            if x0<0.5 or y0<0.5 or x1>W-0.5 or y1>H-0.5: errs.append("%s CLIPPED bbox %.1f %.1f %.1f %.1f in %dx%d"%(i,x0,y0,x1,y1,W,H))
            elif x0<2.5 or y0<2.5 or x1>W-2.5 or y1>H-2.5: errs.append("%s tight pad bbox %.1f %.1f %.1f %.1f in %dx%d"%(i,x0,y0,x1,y1,W,H))
            if (x1-x0)<W*0.6 and (y1-y0)<H*0.6: errs.append("%s small in box %.0fx%.0f of %dx%d"%(i,x1-x0,y1-y0,W,H))
    return errs
RECOL={"fill":"#FFE3EC","accent":"#E4572E","detail":"#17BEBB","outline":"#7A1F5C","fill2":"#B8E986"}
def sheet(icons,path,size=160,cols=6,bg=(255,255,255),recolor=False,label=True):
    pad=12; lh=16 if label else 0
    rows=(len(icons)+cols-1)//cols
    S=Image.new("RGB",(cols*(size+pad)+pad,rows*(size+pad+lh)+pad),bg)
    dr=ImageDraw.Draw(S)
    for n,ic in enumerate(icons):
        col=ic["colors"]
        if recolor: col={k:RECOL.get(k,"#00AA00") for k in col}
        W,H=map(int,ic["viewBox"].split()[2:])
        sc=size/max(W,H)
        png=cairosvg.svg2png(bytestring=wrap(ic,col,0).encode(),output_width=max(1,round(W*sc)),output_height=max(1,round(H*sc)))
        im=Image.open(io.BytesIO(png)).convert("RGBA")
        x=pad+(n%cols)*(size+pad); y=pad+(n//cols)*(size+pad+lh)
        S.paste(im,(x+(size-im.width)//2,y+(size-im.height)//2),im)
        if label: dr.text((x,y+size+2),ic["id"][:26],fill=(90,90,90) if bg[0]>128 else (200,200,200))
    S.save(path)
if __name__=="__main__":
    which=sys.argv[1:] or list(MINE)
    for e_ in check(): print("ERR",e_)
    for b in which:
        fn=os.path.join(OUT,b)
        if not os.path.exists(fn): continue
        icons=json.load(open(fn))["icons"]; stem=b[:-5]
        per=30
        for k in range(0,len(icons),per):
            sheet(icons[k:k+per],os.path.join(HERE,"%s_%d.png"%(stem,k//per+1)))
        sheet(icons,os.path.join(HERE,stem+"_dark.png"),size=96,cols=10,bg=(30,32,44))
        sheet(icons,os.path.join(HERE,stem+"_48.png"),size=48,cols=14,label=False)
        sheet(icons,os.path.join(HERE,stem+"_recolor.png"),size=96,cols=10,recolor=True)
        print(b,len(icons))
