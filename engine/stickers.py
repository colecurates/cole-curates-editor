"""Procedural 'emo beach' stickers: dark 3D chrome stars, sparkles, swirls, seashells.
Everything is generated from code (no third-party art)."""
import numpy as np, cv2, math, sys, os
from PIL import Image, ImageFilter

SEAFOAM=(98,232,196); CORAL=(255,111,97); CARIB=(0,170,228)

def bulge(mask, power=0.6):
    d=cv2.distanceTransform((mask>0).astype(np.uint8),cv2.DIST_L2,5)
    if d.max()>0: d=d/d.max()
    return d**power

def chrome(mask, height, ridges=None, rim=SEAFOAM, size=None):
    h=height.copy()
    if ridges is not None: h=h+ridges
    h=cv2.GaussianBlur(h,(0,0),1.2)
    gy,gx=np.gradient(h*60)
    n=np.dstack([-gx,-gy,np.ones_like(h)]); n/=np.linalg.norm(n,axis=2,keepdims=True)
    L=np.array([-0.5,-0.7,0.6]); L/=np.linalg.norm(L)
    diff=np.clip((n*L).sum(2),0,1)
    V=np.array([0,0,1.0]); R=2*n[...,2:3]*n-V  # reflection of view
    spec=np.clip((R*L).sum(2),0,1)**28
    # environment: up = caribbean blue, horizon dark, down = coral
    ry=R[...,1]
    env=np.zeros(mask.shape+(3,))
    up=np.clip(-ry,0,1)[...,None]; dn=np.clip(ry,0,1)[...,None]
    env=up*np.array(CARIB)*0.85+dn*np.array(CORAL)*0.7
    base=np.array([22,20,30.0])
    col=base+env*(0.35+0.65*(1-n[...,2:3]))+diff[...,None]*35+spec[...,None]*255
    # band of seafoam reflection
    band=np.exp(-((R[...,0]+0.25)**2)/0.01)[...,None]
    col+=band*np.array(SEAFOAM)*0.5
    col=np.clip(col,0,255).astype(np.uint8)
    a=(mask>0).astype(np.uint8)*255
    img=Image.fromarray(np.dstack([col,a]),'RGBA')
    # glow outline
    m=Image.fromarray(a).filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(6))
    glow=Image.new('RGBA',img.size,rim+(0,)); glow.putalpha(m.point(lambda v:int(v*0.9)))
    out=Image.alpha_composite(glow,img)
    return out

def poly_mask(S,pts):
    m=np.zeros((S,S),np.uint8); cv2.fillPoly(m,[np.array(pts,np.int32)],255); return m

def star(S=512,points=5,inner=0.45,sharp=False):
    c=S/2; R=S*0.42; pts=[]
    for i in range(points*2):
        r=R if i%2==0 else R*inner
        a=-math.pi/2+i*math.pi/points
        pts.append((c+r*math.cos(a),c+r*math.sin(a)))
    m=poly_mask(S,pts)
    if not sharp: m=cv2.GaussianBlur(m,(0,0),3); m=(m>127).astype(np.uint8)*255
    return chrome(m,bulge(m,0.55))

def sparkle(S=512):
    c=S/2; pts=[]
    for i in range(400):
        a=i/400*2*math.pi
        # astroid-like 4-point sparkle
        x=math.cos(a)**3; y=math.sin(a)**3
        pts.append((c+x*S*0.44,c+y*S*0.44))
    m=poly_mask(S,pts); m=cv2.dilate(m,np.ones((9,9),np.uint8))
    return chrome(m,bulge(m,0.45),rim=CORAL)

def swirl(S=512):
    m=np.zeros((S,S),np.uint8); c=S/2
    pts=[]
    for i in range(900):
        t=i/900*3.2*math.pi
        r=S*0.04+S*0.13*t/math.pi
        pts.append((c+r*math.cos(t),c+r*math.sin(t)))
    for i,(x,y) in enumerate(pts):
        w=int(6+22*i/len(pts)); cv2.circle(m,(int(x),int(y)),w,255,-1)
    return chrome(m,bulge(m,0.5),rim=CARIB)

def shell(S=512):
    c=S/2; m=np.zeros((S,S),np.uint8)
    base=(c,S*0.82); R=S*0.62; pts=[base]
    ang=np.linspace(-math.pi*0.86,-math.pi*0.14,200)
    for a in ang:
        wob=1+0.04*abs(math.sin(a*11*2))
        pts.append((base[0]+R*wob*math.cos(a),base[1]+R*wob*math.sin(a)))
    cv2.fillPoly(m,[np.array(pts,np.int32)],255)
    # little hinge "ears"
    cv2.fillPoly(m,[np.array([(c-70,S*0.84),(c+70,S*0.84),(c+40,S*0.74),(c-40,S*0.74)],np.int32)],255)
    yy,xx=np.mgrid[0:S,0:S]
    theta=np.arctan2(yy-base[1],xx-base[0])
    ridges=0.18*(0.5+0.5*np.cos(theta*22))
    rr=np.hypot(xx-base[0],yy-base[1])/R
    ridges*=np.clip(rr*1.4,0,1)
    return chrome(m,bulge(m,0.5)*0.8,ridges=ridges,rim=CORAL)

if __name__=='__main__':
    out=sys.argv[1] if len(sys.argv)>1 else 'assets'
    os.makedirs(out,exist_ok=True)
    for name,fn in [('star',star),('star4',lambda:star(points=4,inner=0.32,sharp=True)),('sparkle',sparkle),('swirl',swirl),('shell',shell)]:
        im=fn(); im=im.crop(im.getbbox()); im.save(f'{out}/{name}.png'); print(name,im.size)
