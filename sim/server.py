"""Local simulation dashboard. Not a real-vessel control server."""
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
import json, threading, time, argparse, math
import numpy as np
import joblib
from core import Simulation, idw, NAMES, threshold
sim=Simulation(seed=42)
lock=threading.Lock()
last_browser=time.monotonic()
asset=Path(__file__).parent
bundle=joblib.load(asset/'results/ai.joblib') if (asset/'results/ai.joblib').exists() else None

def clean(v):
    if isinstance(v,np.ndarray): return clean(v.tolist())
    if isinstance(v,(list,tuple)): return [clean(i) for i in v]
    if isinstance(v,dict): return {k:clean(i) for k,i in v.items()}
    if isinstance(v,(float,np.floating)):return float(v) if math.isfinite(v) else None
    return v

def state():
    b=sim.boat
    rows=np.array(sim.rows[-180:])
    z=rows[-1,3:7] if len(rows) else np.full(4,np.nan)
    ai=bool(bundle['model'].score_samples(z.reshape(1,-1))[0]<bundle['cut']) if bundle and np.isfinite(z).all() else None
    maps=[]
    if len(rows):
        x,y=np.meshgrid(np.linspace(0,60,21),np.linspace(0,40,15))
        q=np.c_[x.ravel(),y.ravel()]
        maps=[idw(rows[:,1:3],rows[:,3+k],q).reshape(15,21) for k in range(4)]
    return clean(dict(t=sim.t,x=b.x,y=b.y,heading=b.psi,mode=sim.mode,
        reason=sim.reason,estop=sim.estop,left=sim.left,right=sim.right,
        battery=sim.battery,waypoint=sim.index,total=len(sim.wps),wps=sim.wps,
        sensors=z,ai=ai,rule=bool(threshold(z)) if np.isfinite(z).all() else None,
        track=np.array(sim.nav[-1500:])[:,1:3] if sim.nav else [],
        history=rows[:,:7] if len(rows) else [],maps=maps))

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def reply(self,data,code=200,mime='application/json'):
        raw=data if isinstance(data,bytes) else json.dumps(data,allow_nan=False).encode()
        self.send_response(code);self.send_header('Content-Type',mime)
        self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(raw)
    def do_GET(self):
        global last_browser
        if self.path=='/':return self.reply((asset/'dashboard.html').read_bytes(),mime='text/html; charset=utf-8')
        if self.path=='/state':
            with lock:
                last_browser=time.monotonic()
                return self.reply(state())
        if self.path=='/export':
            with lock:
                rows=np.array(sim.rows)
                header='t,x,y,do,ph,temperature,turbidity,true_do,true_ph,true_temperature,true_turbidity\n'
                content=header+'\n'.join(','.join(map(str,row)) for row in rows)
            return self.reply(content.encode(),mime='text/csv')
        self.reply({'error':'not found'},404)
    def do_POST(self):
        global sim,last_browser
        try:
            n=int(self.headers.get('Content-Length','0'))
            if n>16000:raise ValueError('payload too large')
            cmd=json.loads(self.rfile.read(n))
            with lock:
                last_browser=time.monotonic()
                action=cmd['action']
                if action=='restart':sim=Simulation(seed=42)
                elif action=='stop':sim.command(stop=True)
                elif action=='reset':sim.command(reset=True)
                elif action=='auto':sim.command('AUTO')
                elif action=='manual':
                    l,r=float(cmd.get('left',0)),float(cmd.get('right',0))
                    if not all(map(math.isfinite,[l,r])):raise ValueError('finite commands required')
                    sim.command('MANUAL',left=l,right=r)
                elif action=='link':sim.link=not sim.link
                elif action=='obstacle':sim.obstacle=not sim.obstacle
                elif action=='battery':sim.battery=19
                elif action=='waypoints':
                    points=np.asarray(cmd['points'],dtype=float)
                    if points.ndim!=2 or points.shape[1]!=2 or not 1<=len(points)<=100:raise ValueError('1-100 x,y points')
                    if not (np.isfinite(points).all() and ((points[:,0]>2)&(points[:,0]<58)&(points[:,1]>2)&(points[:,1]<38)).all()):raise ValueError('points outside permitted zone')
                    sim.command('MANUAL');sim.wps=points.tolist();sim.index=0
                    sim.start=np.array([sim.boat.x,sim.boat.y])
                else:raise ValueError('unknown action')
            self.reply({'ok':True})
        except (ValueError,KeyError,TypeError) as e:self.reply({'error':str(e)},400)

def loop():
    while True:
        started=time.monotonic()
        with lock:
            sim.step(heartbeat=(time.monotonic()-last_browser<.8))
        time.sleep(max(0,.1-(time.monotonic()-started)))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--host',default='127.0.0.1');parser.add_argument('--port',type=int,default=8765);args=parser.parse_args()
    threading.Thread(target=loop,daemon=True).start()
    print(f'SIMULATION ONLY http://{args.host}:{args.port}',flush=True)
    ThreadingHTTPServer((args.host,args.port),Handler).serve_forever()
