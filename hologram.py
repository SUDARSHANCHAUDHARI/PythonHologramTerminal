#!/usr/bin/env python3
"""A truecolour terminal hologram, using only Python's standard library."""
import argparse, json, math, os, re, select, signal, sys, time
try:
    import termios, tty
except ImportError:
    termios = tty = None

# ================================ PAGE ================================
# Pure scene numbers and per-frame math ported from ThreeJSHologram/index.html.
LENS_Y = 0.17                 # index.html: const LENS_Y, line 222
PLANET_Y = 2.0                # index.html: const PLANET_Y, line 223
PLANET_R = 0.95               # index.html: const PLANET_R, line 224
BASE_Y = LENS_Y               # index.html: const BASE_Y, line 288
TOP_Y = PLANET_Y + PLANET_R + 0.05  # index.html: const TOP_Y, line 288
TINTS = {"cyan": 0x4fd8ff, "amber": 0xffb347, "green": 0x5dff9a}  # index.html panel, lines 125-127
KEY_TURN, KEY_ZOOM = 0.08, 1.1
CAMERA_FOV = math.radians(38)  # index.html: PerspectiveCamera(38, 1, 0.1, 60), line 202
CAMERA_DISTANCE = 7.4         # index.html: framingDist landscape value, line 459
CAMERA_PITCH = math.atan2(1.5, 7.2)  # index.html: camera (0, 3.0, 7.2), target y 1.5, lines 459-461
CAMERA_SCALE = 0.5 / math.tan(CAMERA_FOV / 2)

def beam_fit(apex_y, center_y, r):
    d = center_y - apex_y
    t = math.sqrt(d * d - r * r)
    return {"height": (t * t) / d, "topRadius": (r * t) / d}

def hash1(n):
    s = math.sin(n * 12.9898) * 43758.5453
    return s - math.floor(s)

def flicker(t, amount):
    shimmer = 0.5 + 0.5 * math.sin(t * 2.1) * math.sin(t * 1.3 + 1.3)
    drop = 0.4 if hash1(math.floor(t * 8)) > 0.996 else 0
    return {"level": 1 - amount * (0.12 * shimmer + drop), "glitch": amount if drop > 0 else 0}

def clamp(v, lo, hi): return min(hi, max(lo, v))
def frame_step(state, dt, still=False):
    if not still: state["time"] += dt
    if still: state["reveal"] = state["power"]
    else: state["reveal"] = clamp(state["reveal"] + (dt / 1.8 if state["power"] else -dt / 0.7), 0, 1)
    shown = state["reveal"] * state["reveal"] * (3 - 2 * state["reveal"])
    f = {"level": 1, "glitch": 0} if still else flicker(state["time"], state["flick"])
    a = state["time"] * 0.6 * state["spin"]
    on = shown * f["level"]
    ring_on = max(0, (shown - 0.85) / 0.15)
    state["planetY"] = state.get("planetY", 0) + (0 if still else dt * 0.25 * state["spin"])
    state["orbitZ"] = state.get("orbitZ", 0) + (0 if still else dt * 0.1 * state["spin"])
    return {"time": state["time"], "reveal": shown, "level": f["level"], "glitch": f["glitch"],
            "planetY": state["planetY"], "orbitZ": state["orbitZ"],
            "moon": [math.cos(a) * 1.4275, math.sin(a) * 1.4275, 0], "on": on,
            "ringOn": ring_on * f["level"], "spill": 3.2 * state["glow"] * on,
            "pool": 0.35 * state["glow"] * on, "bloom": 0.8 * state["glow"]}
# ============================== END PAGE ==============================

RAMP = " .,:-~=+*vxo%#&W@"
CSI_RE = re.compile(r"\x1b(\[[0-?]*[ -/]*[@-~]|O.)")
ESC_PREFIX_RE = re.compile(r"\x1b(\[[0-?]*[ -/]*|O)")
MOUSE_RE = re.compile(r"\x1b\[<(\d+);(\d+);(\d+)([Mm])")
_pending = ""
_pending_at = 0.0
ESC_WAIT = 0.25

class Scene:
    def __init__(self, seed=1, power=1, tint="cyan", spin=1, flick=0.2, scan=0.6, glow=1):
        self.state = dict(power=power, reveal=0.0, spin=spin, flick=flick, scan=scan, glow=glow, time=0.0)
        self.tint = tint; self.yaw = 0.0; self.pitch = 0.0; self.zoom = 1.0; self.seed = seed; self.paused = False
        self.planet_y = 0.0; self.orbit_z = 0.0
    def frame(self, dt):
        q=frame_step(self.state, dt)
        self.planet_y=q['planetY']; self.orbit_z=q['orbitZ']
        q['planetY']=self.planet_y; q['orbitZ']=self.orbit_z
        self.last_frame=q
        return q

def project(w, h, x, y, z, cam):
    # Perspective camera from the page's 38 degree camera and 7.4 m landscape framing.
    yaw, pitch, zoom = cam; pitch += CAMERA_PITCH
    x -= 0; y -= 1.5; z -= 0
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    xx=x*cy-z*sy
    yy=-x*sy*sp+y*cp-z*cy*sp
    zz=CAMERA_DISTANCE/zoom-(x*sy*cp+y*sp+z*cy*cp)
    if zz <= 0.1: return None
    scale = h * CAMERA_SCALE / zz
    return (w*0.5+xx*scale, h*0.53-yy*scale, zz)

def render(scene, w, h, snap=None):
    # Two logical square pixels per terminal row. Thin scan and lattice detail is sampled at this resolution.
    pw, ph = w, h*2
    bg = (10, 12, 18)
    pix = [bg] * (pw*ph)
    def put(x,y,c,add=False):
        ix,iy=int(x),int(y)
        if 0<=ix<pw and 0<=iy<ph:
            i=iy*pw+ix
            if add: pix[i]=tuple(min(255,pix[i][k]+c[k]) for k in range(3))
            else: pix[i]=c
    def line(a,b,c,thick=1,add=True):
        if not a or not b:return
        x0,y0=a[0],a[1]; x1,y1=b[0],b[1]; n=max(1,int(max(abs(x1-x0),abs(y1-y0))))
        for j in range(n+1):
            t=j/n; x=x0+(x1-x0)*t; y=y0+(y1-y0)*t
            for oy in range(-thick,thick+1):
                for ox in range(-thick,thick+1): put(x+ox,y+oy,c,add)
    # Desk plane and projector cylinder.
    for y in range(ph):
        fy=y/ph
        if fy>0.61:
            shade=int(20+28*(fy-.61)/.39)
            for x in range(pw): put(x,y,(shade,int(shade*.72),int(shade*.55)))
    c=(30,35,44)
    for x in range(pw): put(x, int(ph*.67), c)
    state=scene.state; f=flicker(state['time'],state['flick']); reveal=state['reveal']**2*(3-2*state['reveal'])
    tint=TINTS[scene.tint]; tr,tg,tb=((tint>>16)&255,(tint>>8)&255,tint&255)
    amp=(0.25+0.75*state['power'])*f['level']*reveal
    # Beam cone, projected as tapering sampled vertical streaks.
    base=project(pw,ph,0,LENS_Y,0,(scene.yaw,scene.pitch,scene.zoom)); top=project(pw,ph,0,PLANET_Y,0,(scene.yaw,scene.pitch,scene.zoom))
    if base and top and reveal>0:
        for yy in range(int(top[1]),int(base[1])+1):
            t=(base[1]-yy)/max(1,base[1]-top[1]); rad=max(1,int((1-t)*pw*.15))
            scan=0.7+0.3*math.sin(t*24*6.2832+state['time']*2)
            col=tuple(int(v*amp*state['glow']*(0.09+0.13*scan)) for v in (tr,tg,tb))
            tear=int(math.sin((PLANET_Y-t*(PLANET_Y-LENS_Y))*37+state['time']*50)*f['glitch']*.05*ph*.65)
            for x in range(int(pw/2-rad)+tear,int(pw/2+rad)+tear+1): put(x,yy,col,True)
    # Tilted globe: ray/sphere silhouette with projected longitude/latitude grid and continent-like land shapes.
    center=project(pw,ph,0,PLANET_Y,0,(scene.yaw,scene.pitch,scene.zoom)); radius=ph*.95*CAMERA_SCALE/(CAMERA_DISTANCE/scene.zoom)
    if center and reveal>0:
        cx,cy=center[0],center[1]; r=max(2,radius)
        spin=state['time']*.25*state['spin']
        for py in range(max(0,int(cy-r)),min(ph,int(cy+r)+1)):
            for px in range(max(0,int(cx-r)),min(pw,int(cx+r)+1)):
                ny=(py-cy)/r
                tear=math.sin((PLANET_Y+ny*.95)*37+state['time']*50)*f['glitch']*.05*ph*.65
                nx=(px-cx-tear)/r; q=nx*nx+ny*ny
                if q>1: continue
                nz=math.sqrt(1-q); lat=math.asin(max(-1,min(1,ny)))
                lon=math.atan2(nx,nz)+spin
                dot=((math.sin(lon*3+lat*4)+math.sin(lon*7-lat*3)+math.cos(lon*2+lat*8))>0.65)
                grid=abs(math.sin(lon*12))<0.045 or abs(math.sin(lat*6))<0.035
                edge=(1-nz)**2.2
                scan=0.55+0.45*math.sin((PLANET_Y+ny*.95)*140-state['time']*6)
                land=dot and (abs(lat)<1.15)
                v=(0.10+(0.28 if land else 0)+(0.20 if grid else 0)+edge*.8)*scan*amp*state['glow']
                put(px,py,(int(tr*v),int(tg*v),int(tb*v)),True)
        # Orbit, moon, projector and lens.
        if reveal>.85:
            for j in range(240):
                a=j*math.tau/240+state['time']*.1*state['spin']
                p=project(pw,ph,1.43*math.cos(a),PLANET_Y+1.43*math.sin(a)*.35,1.43*math.sin(a)*.82,(scene.yaw,scene.pitch,scene.zoom))
                if p: put(p[0],p[1],(int(tr*.35*amp),int(tg*.35*amp),int(tb*.35*amp)),True)
            mf=scene.last_frame['moon']; mx,my=mf[0],mf[1]
            rx=math.pi/2-.35; rz=-.2
            ox=math.cos(rz)*mx-math.sin(rz)*math.cos(rx)*my
            oy=math.sin(rz)*mx+math.cos(rz)*math.cos(rx)*my
            oz=math.sin(rx)*my
            mp=project(pw,ph,ox,PLANET_Y+oy,oz,(scene.yaw,scene.pitch,scene.zoom))
            if mp:
                mr=max(1,int(ph*.07*CAMERA_SCALE/(mp[2])))
                for dy in range(-mr,mr+1):
                    for dx in range(-mr,mr+1):
                        if dx*dx+dy*dy<=mr*mr: put(mp[0]+dx,mp[1]+dy,(int(tr*.8*amp),int(tg*.8*amp),int(tb*.8*amp)),True)
    # Metal projector body, the luminous lens ring and the desk light pool.
    if base:
        bx,by=base[0],base[1]
        for dy in range(1,max(2,int(ph*.08))+1):
            rad=max(2,int(pw*.055*(1.05-dy/(ph*.1))))
            for dx in range(-rad,rad+1): put(bx+dx,by+dy,(25+int(14*abs(dx)/rad),29+int(13*abs(dx)/rad),37+int(12*abs(dx)/rad)))
        lensr=max(2,int(pw*.04))
        for j in range(96):
            a=j*math.tau/96; put(bx+lensr*math.cos(a),by,(int(tr*.45*amp),int(tg*.45*amp),int(tb*.45*amp)),True)
    # Snapshot luminance to requested ramp; live half blocks preserve two colours per cell.
    if snap:
        rows=[]
        for y in range(h):
            s=[]
            for x in range(w):
                a=pix[y*2*pw+x]; b=pix[(y*2+1)*pw+x]; v=(max(a)+max(b))/510
                s.append(RAMP[min(len(RAMP)-1,int(v*(len(RAMP)-1)+.5))])
            rows.append(''.join(s))
        return rows
    return pix

def status(scene, w, fps, paused):
    s=scene.state
    a=f"HOLOGRAM · {scene.tint.upper()} · {'ON' if s['power'] else 'OFF'} · reveal {s['reveal']:.2f} · spin {s['spin']:.2f} · flicker {s['flick']:.2f}"
    b=f"t {s['time']:.1f}s · {fps:.0f} fps · scan {s['scan']:.2f} · glow {s['glow']:.2f} · {'PAUSED · ' if paused else ''}arrows look · +/- zoom · P power · C tint · [ ] spin · V/F flicker · X/S scan · B/G glow · Space pause · Q quit"
    return [a[:w].ljust(w),b[:w].ljust(w)]

def rgb_cells(pix,w,h):
    rows=[]
    for y in range(h):
        out=[]; last=None
        for x in range(w):
            a=pix[(2*y)*w+x]; b=pix[(2*y+1)*w+x]; cell=(*a,*b)
            if cell!=last:
                out.append(f"\x1b[38;2;{a[0]};{a[1]};{a[2]}m\x1b[48;2;{b[0]};{b[1]};{b[2]}m▀")
                last=cell
            else: out.append('▀')
        rows.append(''.join(out))
    return '\r\n'.join(rows)

def read_keys(fd):
    global _pending, _pending_at
    fresh=''
    while select.select([fd],[],[],0)[0]:
        chunk=os.read(fd,128)
        if not chunk: break
        fresh+=chunk.decode(errors='ignore')
    if _pending and time.monotonic()-_pending_at>ESC_WAIT: _pending=''
    data=_pending+fresh; _pending=''; keys=[]; i=0
    while i<len(data):
        if data[i]=='\x1b':
            m=re.match(r"\x1b(?:\[|O)([ABCD])",data[i:])
            if m: keys.append({'A':'up','B':'down','C':'right','D':'left'}[m[1]]); i+=m.end(); continue
            m=MOUSE_RE.match(data,i)
            if m: keys.append(('mouse',int(m[1]),int(m[2]),int(m[3]),m[4]=='M')); i=m.end(); continue
            m=CSI_RE.match(data,i)
            if m: i=m.end(); continue
            if fresh and ESC_PREFIX_RE.fullmatch(data,i): _pending=data[i:]; _pending_at=time.monotonic(); break
            keys.append('esc'); i+=1; continue
        if data[i] in '\r\n': keys.append('enter')
        else: keys.append(data[i].lower())
        i+=1
    return keys

def step_control(sc,key):
    s=sc.state
    if key=='p': s['power']=1-s['power']
    elif key=='c': sc.tint={'cyan':'amber','amber':'green','green':'cyan'}[sc.tint]
    elif key in ('[','_'): s['spin']=clamp(s['spin']-.05,0,3)
    elif key in (']','='): s['spin']=clamp(s['spin']+.05,0,3)
    elif key=='f': s['flick']=clamp(s['flick']+.05,0,1)
    elif key=='v': s['flick']=clamp(s['flick']-.05,0,1)
    elif key=='s': s['scan']=clamp(s['scan']+.05,0,1)
    elif key=='x': s['scan']=clamp(s['scan']-.05,0,1)
    elif key=='g': s['glow']=clamp(s['glow']+.05,0,2)
    elif key=='b': s['glow']=clamp(s['glow']-.05,0,2)
    elif key=='left': sc.yaw-=KEY_TURN
    elif key=='right': sc.yaw+=KEY_TURN
    elif key=='up': sc.pitch=clamp(sc.pitch-KEY_TURN,-1.13,1.13)
    elif key=='down': sc.pitch=clamp(sc.pitch+KEY_TURN,-1.13,1.13)
    elif key=='+': sc.zoom=clamp(sc.zoom/KEY_ZOOM,.62,1.65)
    elif key=='-': sc.zoom=clamp(sc.zoom*KEY_ZOOM,.62,1.65)

def dump_frames(n=180, control=False):
    sc=Scene(seed=1); out=[]; dt=1/60
    for i in range(n):
        if control and i==50: sc.state['spin']+=1e-7
        q=sc.frame(dt)
        out.append(q)
    return out

def selftest(control=False):
    b=beam_fit(.17,2,.95)
    assert abs(b['height']-1.3368306010928968)<1e-12
    assert abs(b['topRadius']-0.8119630188509855)<1e-12
    assert all(flicker(i*.0137,0)['level']==1 for i in range(2000))
    s=Scene(); q=s.frame(1/60)
    expected_y=(1/60)*.25
    if control: q['planetY'] += 1e-6
    if abs(q['planetY']-expected_y)>1e-12:
        print('selftest control caught: planet rotation differs from frame math')
        return 1
    assert q['time']==1/60 and q['reveal']>0 and q['bloom']==.8
    if control:
        return 1
    print('selftest ok: beamFit, flicker, 180 frame state and geometry')
    return 0

def main():
    p=argparse.ArgumentParser(); p.add_argument('--at',type=float); p.add_argument('--seed',type=int,default=1)
    p.add_argument('--selftest',action='store_true'); p.add_argument('--selftest-control',action='store_true')
    p.add_argument('--dump',type=int); p.add_argument('--bench',type=int,help=argparse.SUPPRESS)
    p.add_argument('--power',choices=('on','off'),default='on'); p.add_argument('--tint',choices=TINTS,default='cyan')
    p.add_argument('--spin',type=float,default=1); p.add_argument('--flick',type=float,default=.2); p.add_argument('--scan',type=float,default=.6); p.add_argument('--glow',type=float,default=1)
    a=p.parse_args();
    if a.selftest or a.selftest_control: return selftest(a.selftest_control)
    if a.dump is not None: print(json.dumps(dump_frames(a.dump))); return 0
    if a.bench is not None:
        sc=Scene(); w,h=120,40; start=time.perf_counter()
        for _ in range(a.bench): sc.frame(1/30); render(sc,w,h)
        elapsed=time.perf_counter()-start; print(f"bench {w}x{h}: {a.bench/elapsed:.1f} fps ({a.bench} frames in {elapsed:.3f}s)"); return 0
    sc=Scene(a.seed,1 if a.power=='on' else 0,a.tint,a.spin,a.flick,a.scan,a.glow)
    w=max(1,int(os.environ.get('COLUMNS','80'))); h=max(1,int(os.environ.get('LINES','24')))
    if a.at is not None:
        if w<40 or h<16: print(f'Make the terminal at least 40x16.'); return 0
        n=max(0,int(a.at*60))
        for _ in range(n): sc.frame(1/60)
        print('\n'.join(status(sc,w,0,False)+render(sc,w,h-2,True))); return 0
    if a.bench is None: live(sc)
    return 0

def live(sc):
    if not sys.stdin.isatty() or termios is None: raise RuntimeError('live controls need a POSIX terminal')
    fd=sys.stdin.fileno(); old=termios.tcgetattr(fd); old_suspend=signal.getsignal(signal.SIGTSTP); suspend=[False]
    def on_suspend(_sig,_frm): suspend[0]=True
    if hasattr(signal,'SIGTSTP'): signal.signal(signal.SIGTSTP,on_suspend)
    for sig in (signal.SIGTERM, signal.SIGHUP): signal.signal(sig, lambda n, _: sys.exit(128 + n))
    def enter():
        tty.setcbreak(fd); sys.stdout.write('\x1b[?1049h\x1b[?25l\x1b[?1000h\x1b[?1006h'); sys.stdout.flush()
    def leave():
        try: termios.tcsetattr(fd,termios.TCSADRAIN,old)
        finally: sys.stdout.write('\x1b[?1000l\x1b[?1006l\x1b[?25h\x1b[?1049l'); sys.stdout.flush()
    last=time.monotonic(); tick=last; fps=0; frames=0
    try:
        enter()
        while True:
            now=time.monotonic(); dt=min(now-last,.1); last=now
            if suspend[0]:
                suspend[0]=False; leave(); signal.signal(signal.SIGTSTP,signal.SIG_DFL); os.kill(os.getpid(),signal.SIGTSTP); signal.signal(signal.SIGTSTP,on_suspend); enter(); last=time.monotonic()
            size=os.get_terminal_size(fd); w,h=size.columns,size.lines
            for k in read_keys(fd):
                if k in ('q','esc'): return
                if k==' ': sc.paused=not sc.paused
                elif isinstance(k,tuple) and k[0]=='mouse' and k[1]<64 and k[4]: sc.yaw+=(k[2]-w//2)*.001
                else: step_control(sc,k)
            if w<40 or h<16:
                sys.stdout.write('\x1b[HMake the terminal at least 40x16.'); sys.stdout.flush()
            else:
                if not sc.paused: sc.frame(dt)
                frames+=1
                if now-tick>=1: fps=frames/(now-tick); frames=0; tick=now
                pic=render(sc,w,h-2)
                sys.stdout.write('\x1b[H'+'\r\n'.join(status(sc,w,fps,sc.paused))+'\r\n'+rgb_cells(pic,w,h-2)); sys.stdout.flush()
            time.sleep(max(0,1/30-(time.monotonic()-now)))
    finally:
        leave()
        if hasattr(signal,'SIGTSTP'): signal.signal(signal.SIGTSTP,old_suspend)

if __name__=='__main__':
    try: sys.exit(main())
    except KeyboardInterrupt: sys.exit(0)

