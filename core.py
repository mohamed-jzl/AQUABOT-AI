"""AQUABOT V1: pedagogical 3-state planar dynamics; SI units."""
from dataclasses import dataclass, field
import math
import numpy as np

NAMES = ['do', 'ph', 'temperature', 'turbidity']
SIGMA = np.array([.12, .04, .12, .8])

def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi

def route():
    return [(x, y) for i, y in enumerate([5, 15, 25, 35])
            for x in ([5, 55] if i % 2 == 0 else [55, 5])][1:]

def water(x, y, t, center=(40., 25.), kind='local'):
    """Synthetic field, not an ecological or oxygen mass-balance model."""
    g = np.exp(-((np.asarray(x)-center[0])**2 +
                 (np.asarray(y)-center[1])**2) / (2*6**2))
    growth = np.clip((t-60)/120, 0, 1)
    if kind == 'normal':
        growth = 0.
    if kind == 'global':
        g = np.ones_like(g)
    do = 7. + .15*np.sin(t/300) - 4*growth*g
    ph = 7.5 + .15*np.sin(np.asarray(x)/12) + .5*growth*g
    temp = 24. + .8*np.asarray(y)/40 + .5*growth*g
    turb = 12. + np.asarray(x)/60 + 9*growth*g
    return np.stack(np.broadcast_arrays(do, ph, temp, turb), axis=-1)

@dataclass
class Boat:
    x: float = 5.
    y: float = 5.
    psi: float = 0.
    u: float = 0.
    r: float = 0.
    mass: float = 8.
    inertia: float = .8
    drag: float = 10.
    yaw_drag: float = 1.2
    arm: float = .18

    def step(self, left, right, dt, current=(0., 0.)):
        left, right = np.clip([left, right], -5, 5)
        self.u += dt*(left+right-self.drag*self.u)/self.mass
        self.r += dt*(self.arm*(right-left)-self.yaw_drag*self.r)/self.inertia
        self.psi = wrap(self.psi + dt*self.r)
        self.x += dt*(self.u*math.cos(self.psi)+current[0])
        self.y += dt*(self.u*math.sin(self.psi)+current[1])

@dataclass
class Sensor:
    rng: object
    bias: np.ndarray = field(default_factory=lambda: np.zeros(4))
    tau: float = 2.
    missing: float = .02
    value: object = None

    def read(self, truth, dt=1.):
        if self.value is None:
            self.value = np.array(truth, dtype=float)
        a = 1-math.exp(-dt/self.tau)
        self.value += a*(truth-self.value)
        z = self.value + self.bias + self.rng.normal(size=4)*SIGMA
        if self.rng.random() < self.missing:
            return np.full(4, np.nan)
        return z

class Simulation:
    def __init__(self, seed=0, center=(40.,25.), kind='local', gps=0.,
                 current=(0.,0.), missing=.02, kp=2., kd=.8):
        self.rng = np.random.default_rng(seed)
        self.boat = Boat()
        self.sensor = Sensor(self.rng, missing=missing)
        self.center, self.kind = center, kind
        self.gps, self.current = gps, current
        self.kp, self.kd = kp, kd
        self.wps, self.index = route(), 0
        self.start = np.array([5.,5.])
        self.t, self.next_sample = 0., 0.
        self.mode, self.reason = 'MANUAL', ''
        self.left = self.right = 0.
        self.manual = [0.,0.]
        self.estop = False
        self.link = True
        self.heartbeat = 0.
        self.battery = 100.
        self.obstacle = False
        self.rows, self.nav = [], []
        self.last_error = 0.
        self.last_cross = 0.
        self.arrivals = []

    def command(self, mode=None, left=0., right=0., stop=False, reset=False):
        if stop:
            self.estop = True
        if reset and self.link and self.battery > 20 and not self.obstacle:
            self.estop = False
            self.mode = 'MANUAL'
            self.manual = [0.,0.]
        if mode in ('AUTO','MANUAL') and not self.estop:
            self.mode = mode
            self.manual = np.clip([left,right], -5, 5).tolist()
        self.heartbeat = self.t

    def guidance(self):
        b = self.boat
        pos = np.array([b.x,b.y])+self.rng.normal(0,self.gps,2)
        if self.index >= len(self.wps):
            self.reason = 'MISSION_FINISHED'
            return 0.,0.
        target = np.array(self.wps[self.index])
        dist = np.linalg.norm(pos-target)
        if dist < 1.:
            self.arrivals.append(float(np.linalg.norm(np.array([b.x,b.y])-target)))
            self.start = target.copy()
            self.index += 1
            if self.index >= len(self.wps):
                return 0.,0.
            target = np.array(self.wps[self.index])
        d = target-self.start
        length = np.linalg.norm(d)
        direction = d/max(length,1e-9)
        along = np.dot(pos-self.start,direction)
        aim = self.start+np.clip(along+3,0,length)*direction
        self.last_cross = float(direction[0]*(pos-self.start)[1]-direction[1]*(pos-self.start)[0])
        desired = math.atan2(aim[1]-pos[1],aim[0]-pos[0])
        e = wrap(desired-b.psi)
        self.last_error = e
        moment = np.clip(self.kp*e-self.kd*b.r,-1.5,1.5)
        speed = .6*max(0.,math.cos(e))
        force = np.clip(b.drag*speed+3*(speed-b.u),0,8)
        pair = np.array([(force-moment/b.arm)/2,
                         (force+moment/b.arm)/2])
        pair /= max(1.,np.max(np.abs(pair))/5.)
        return tuple(pair)

    def step(self, dt=.1, heartbeat=True):
        if heartbeat and self.link:
            self.heartbeat = self.t
        b = self.boat
        unsafe = (self.estop or self.t-self.heartbeat > 1 or
                  self.battery < 20 or self.obstacle or
                  not (1 < b.x < 59 and 1 < b.y < 39))
        if unsafe:
            self.mode = 'SAFE'
            self.left = self.right = 0.
            self.reason = ('ESTOP' if self.estop else 'LINK' if self.t-self.heartbeat > 1
                           else 'BATTERY' if self.battery < 20 else
                           'OBSTACLE' if self.obstacle else 'GEOFENCE')
        elif self.mode == 'AUTO':
            self.left,self.right = self.guidance()
        elif self.mode == 'MANUAL':
            self.left,self.right = self.manual
        else:
            self.left = self.right = 0.
        b.step(self.left,self.right,dt,self.current)
        self.t += dt
        self.battery = max(0,self.battery-dt*.001)
        self.nav.append([self.t,b.x,b.y,b.psi,b.u,b.r,self.index,
                         self.last_cross,self.last_error,self.left,self.right])
        if self.t+1e-8 >= self.next_sample:
            truth = water(b.x,b.y,self.t,self.center,self.kind)
            z = self.sensor.read(truth)
            pos = np.array([b.x,b.y])+self.rng.normal(0,self.gps,2)
            self.rows.append([self.t,*pos,*z,*truth])
            self.next_sample += 1.

    def run(self, duration=600.):
        self.command('AUTO')
        for _ in range(round(duration/.1)):
            self.step()
        return np.array(self.rows)

def idw(points, values, queries, radius=12.):
    points,values,queries = map(np.asarray,(points,values,queries))
    good = np.isfinite(values)
    if not good.any():
        return np.full(len(queries),np.nan)
    p,v = points[good],values[good]
    d = np.linalg.norm(queries[:,None,:]-p[None,:,:],axis=2)
    weights = 1/np.maximum(d,.01)**2
    out = (weights@v)/weights.sum(axis=1)
    out[d.min(axis=1)>radius] = np.nan
    return out

def threshold(z):
    z = np.asarray(z)
    return (z[...,0]<5)|(z[...,1]<6.5)|(z[...,1]>8.5)|(z[...,2]>30)|(z[...,3]>30)
