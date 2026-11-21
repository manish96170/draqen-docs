#!/usr/bin/env python3
"""Colour-blind check and search for the chart palette (design-system 2.4).
Machado 2009 matrices (severity 1.0), CIEDE2000. Constraint: every colour >= 3:1 on #FFFFFF and #141517,
hue stays in its family (+-HUE_TOL degrees). Objective: maximise the minimum pairwise dE2000 over
normal vision, deuteranopia, protanopia and tritanopia.
Run: python3 tools/chart-palette/cvd.py            (report current palette)
     python3 tools/chart-palette/cvd.py --search   (search a better palette, fixed seed)"""
import colorsys, math, random, sys, itertools
import numpy as np
from contrast import cr, LIGHT, DARK, OLD
NEW = ["#5E6AD2", "#C2890B", "#30A46C", "#E5484D", "#0DA1BD", "#8E4EC6", "#F7660D", "#8A9099"]  # N19 first correction
V2 = ["#6D86CD", "#E1760F", "#2AA775", "#BA2B57", "#266D8B", "#8525F2", "#D31B0C", "#8A9099"]  # adopted Nov 20 (search, seed 1, hue tol 20)
M = {
 "deut": [[0.367322,0.860646,-0.227968],[0.280085,0.672501,0.047413],[-0.011820,0.042940,0.968881]],
 "prot": [[0.152286,1.052583,-0.204868],[0.114503,0.786281,0.099216],[-0.003882,-0.048116,1.051998]],
 "trit": [[1.255528,-0.076749,-0.178779],[-0.078411,0.930809,0.147602],[0.004733,0.691367,0.303900]]}
def rgb(h): h=h.lstrip("#"); return np.array([int(h[i:i+2],16)/255 for i in (0,2,4)])
def lin(c): return np.where(c<=0.04045,c/12.92,((c+0.055)/1.055)**2.4)
def gam(c): c=np.clip(c,0,1); return np.where(c<=0.0031308,c*12.92,1.055*c**(1/2.4)-0.055)
def lab(l):
    m=np.array([[0.4124,0.3576,0.1805],[0.2126,0.7152,0.0722],[0.0193,0.1192,0.9505]]); x=m@l/np.array([0.95047,1,1.08883])
    f=np.where(x>216/24389,np.cbrt(x),(24389/27*x+16)/116); return np.array([116*f[1]-16,500*(f[0]-f[1]),200*(f[1]-f[2])])
def de2000(a,b):
    L1,a1,b1=a;L2,a2,b2=b; C1=math.hypot(a1,b1);C2=math.hypot(a2,b2);Cm=(C1+C2)/2
    G=0.5*(1-math.sqrt(Cm**7/(Cm**7+25**7))); a1p=(1+G)*a1;a2p=(1+G)*a2
    C1p=math.hypot(a1p,b1);C2p=math.hypot(a2p,b2)
    h1=math.degrees(math.atan2(b1,a1p))%360;h2=math.degrees(math.atan2(b2,a2p))%360
    dL=L2-L1;dC=C2p-C1p
    dh=0 if C1p*C2p==0 else (h2-h1+(360 if h2-h1<-180 else -360 if h2-h1>180 else 0))
    dH=2*math.sqrt(C1p*C2p)*math.sin(math.radians(dh)/2)
    Lm=(L1+L2)/2;Cmp=(C1p+C2p)/2
    hm=h1+h2 if C1p*C2p==0 else (h1+h2)/2+(180 if abs(h1-h2)>180 and h1+h2<360 else -180 if abs(h1-h2)>180 else 0)
    T=1-0.17*math.cos(math.radians(hm-30))+0.24*math.cos(math.radians(2*hm))+0.32*math.cos(math.radians(3*hm+6))-0.20*math.cos(math.radians(4*hm-63))
    Sl=1+0.015*(Lm-50)**2/math.sqrt(20+(Lm-50)**2);Sc=1+0.045*Cmp;Sh=1+0.015*Cmp*T
    Rt=-2*math.sqrt(Cmp**7/(Cmp**7+25**7))*math.sin(math.radians(60*math.exp(-((hm-275)/25)**2)))
    return math.sqrt((dL/Sl)**2+(dC/Sc)**2+(dH/Sh)**2+Rt*(dC/Sc)*(dH/Sh))
def sim(h,kind):
    l=lin(rgb(h)); 
    if kind!="norm": l=np.array(M[kind])@l
    return lab(lin(gam(l)) if kind!="norm" else l)
def report(pal):
    out={}
    for k in ("norm","deut","prot","trit"):
        labs=[sim(h,k) for h in pal]
        out[k]=sorted((de2000(labs[i],labs[j]),i+1,j+1) for i,j in itertools.combinations(range(8),2))[:3]
    return out
def show(name,pal):
    print(name,pal)
    for k,v in report(pal).items(): print("  ",k,"min3:",[(round(d,1),f"{i}-{j}") for d,i,j in v])
    print("   contrast white min %.2f dark min %.2f"%(min(cr(h,LIGHT) for h in pal),min(cr(h,DARK) for h in pal)))
def hexof(h,l,s): r,g,b=colorsys.hls_to_rgb(h,l,s); return "#%02X%02X%02X"%tuple(round(v*255) for v in (r,g,b))
def hue(h): r,g,b=[int(h.lstrip('#')[i:i+2],16)/255 for i in (0,2,4)]; return colorsys.rgb_to_hls(r,g,b)[0]*360
def score(pal):
    return min(v[0][0] for v in report(pal).values())
def search(tol=22,iters=6000,seed=7):
    random.seed(seed); pal=list(NEW); best=score(pal)
    hues=[hue(h) for h in NEW]; fixed={7}  # keep gray
    for _ in range(iters):
        i=random.choice([x for x in range(8) if x not in fixed]); c=list(pal)
        h=(hues[i]+random.uniform(-tol,tol))/360; l=random.uniform(0.28,0.62); s=random.uniform(0.45,0.95)
        cand=hexof(h,l,s)
        if cr(cand,LIGHT)<3.05 or cr(cand,DARK)<3.05: continue
        c[i]=cand; sc=score(c)
        if sc>best: best,pal=sc,c
    return pal
if __name__=="__main__":
    show("OLD",OLD); show("N19 first correction",NEW); show("V2 adopted",V2)
    if "--search" in sys.argv: show("SEARCHED",search())
