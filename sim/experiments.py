"""Run from this directory: python experiments.py. All results are synthetic."""
from pathlib import Path
import json, platform
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.ensemble import IsolationForest
from sklearn.metrics import precision_recall_fscore_support, confusion_matrix
import sklearn
from core import Simulation, Sensor, water, idw, threshold, NAMES
import metrics as M
OUT=Path('results'); OUT.mkdir(exist_ok=True)
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})

# Training and validation use distinct scenario seeds; no temporal row split.
def dataset(seeds, abnormal):
    xx,yy=[],[]
    for seed in seeds:
        rng=np.random.default_rng(seed)
        n=400
        x,y,t=rng.uniform(3,57,n),rng.uniform(3,37,n),rng.uniform(0,600,n)
        center=(rng.uniform(10,50),rng.uniform(8,32))
        z=water(x,y,t,center,'local' if abnormal else 'normal')
        # Ground truth: material depletion >= 1.5 mg/L from paired normal field.
        label=(water(x,y,t,center,'normal')[:,0]-z[:,0]>=1.5)
        z+=rng.normal(size=z.shape)*np.array([.12,.04,.12,.8])
        xx.append(z); yy.append(label)
    return np.vstack(xx),np.hstack(yy)

train,_=dataset(range(0,10),False)
valid,_=dataset(range(100,105),False)
test,labels=dataset(range(200,210),True)
model=IsolationForest(n_estimators=100,random_state=7,contamination='auto').fit(train)
cut=float(np.quantile(model.score_samples(valid),.02))
pred=model.score_samples(test)<cut
ai={}
for name,p in [('threshold',threshold(test)),('isolation_forest',pred)]:
    precision,recall,f1,_=precision_recall_fscore_support(labels,p,average='binary',zero_division=0)
    tn,fp,fn,tp=confusion_matrix(labels,p,labels=[False,True]).ravel()
    ai[name]=dict(precision=float(precision),recall=float(recall),f1=float(f1),
                  fpr=float(fp/(fp+tn)),fnr=float(fn/(fn+tp)),
                  tn=int(tn),fp=int(fp),fn=int(fn),tp=int(tp))
import joblib
joblib.dump({'model':model,'cut':cut},OUT/'ai.joblib')
# Nominal navigation and field reconstruction.
sim=Simulation(seed=42); data=sim.run()
np.savetxt(OUT/'measurements.csv',data,delimiter=',',header='t,x,y,do,ph,temperature,turbidity,true_do,true_ph,true_temperature,true_turbidity',comments='')
nav=np.array(sim.nav)
np.savetxt(OUT/'navigation.csv',nav,delimiter=',',header='t,x,y,psi,u,r,waypoint,cross_error,heading_error,left_N,right_N',comments='')
fig,ax=plt.subplots(figsize=(9,4.8)); ax.plot(nav[:,1],nav[:,2],color='#067c83',label='Trajectoire exécutée')
w=np.array([[5,5]]+sim.wps); ax.plot(w[:,0],w[:,1],'o--',color='#dc8d32',label='Mission demandée')
ax.set(xlim=(0,60),ylim=(0,40),xlabel='x (m)',ylabel='y (m)',title='Navigation nominale - simulation exécutée'); ax.legend(); ax.grid(alpha=.2); fig.tight_layout();fig.savefig(OUT/'trajectory.png',dpi=170);plt.close(fig)
xs,ys=np.meshgrid(np.linspace(0,60,61),np.linspace(0,40,41)); q=np.c_[xs.ravel(),ys.ravel()]
# Stable field after t=180, but sinusoidal background persists: quantify temporal mismatch.
selected=data[data[:,0]>=180]
fig,axs=plt.subplots(2,4,figsize=(12,6)); maps={}
for k,name in enumerate(NAMES):
    truth=water(xs,ys,600)[...,k]
    estimate=idw(selected[:,1:3],selected[:,3+k],q).reshape(xs.shape)
    good=np.isfinite(estimate)
    maps[name]={'rmse':float(np.sqrt(np.mean((estimate[good]-truth[good])**2))), 'coverage':float(good.mean())}
    lo=min(np.nanmin(estimate),truth.min());hi=max(np.nanmax(estimate),truth.max())
    for row,z in enumerate([truth,estimate]):
        im=axs[row,k].imshow(z,origin='lower',extent=[0,60,0,40],vmin=lo,vmax=hi,cmap='viridis',aspect='auto')
        axs[row,k].set_title(name+(' : vérité t=600 s' if row==0 else ' : IDW mesures t>=180 s'),fontsize=9)
        fig.colorbar(im,ax=axs[row,k],shrink=.75)
fig.tight_layout();fig.savefig(OUT/'maps.png',dpi=170);plt.close(fig)
# Paired comparison, identical field / sensor settings, fixed location chosen before trials.
comparison=[]
for kind in ['local','global','normal']:
    for seed in range(20):
        rng=np.random.default_rng(500+seed)
        center=(rng.uniform(10,50),rng.uniform(8,32))
        s=Simulation(seed=seed,center=center,kind=kind); d=s.run()
        fs=Sensor(np.random.default_rng(1000+seed))
        fixed=np.array([fs.read(water(30,20,t,center,kind)) for t in d[:,0]])
        for system,z in [('mobile',d[:,3:7]),('fixed',fixed)]:
            validrow=np.isfinite(z).all(axis=1)
            alarm=validrow & (z[:,0]<5)
            times=d[alarm,0]
            onset=next((float(t) for t in d[:,0] if water(*center,t,center,kind)[0]<5),None)
            after=times[times>=onset] if onset is not None else np.array([])
            comparison.append(dict(kind=kind,seed=seed,system=system,
                detected=int(len(after)>0),delay=float(after[0]-onset) if len(after) else None,
                false_run=int(alarm.any()) if kind=='normal' else None))
pd.DataFrame(comparison).to_csv(OUT/'comparison.csv',index=False)
comp=pd.DataFrame(comparison)
fig,ax=plt.subplots(figsize=(8,4)); rates=comp[comp.kind!='normal'].groupby(['kind','system']).detected.mean().unstack();rates.plot.bar(ax=ax,color=['#e1a044','#087f8c']);ax.set(ylabel='Fraction des 20 essais détectés',xlabel='Scénario',ylim=(0,1.1),title='Comparaison appariée - alerte DO < 5 mg/L');ax.tick_params(axis='x',rotation=0);fig.tight_layout();fig.savefig(OUT/'comparison.png',dpi=170);plt.close(fig)
# Robustness suite: these are simulated fault injections, not certified fail-safes.
rob=[]
for case,kw in [('nominal',{}),('gps_1m',{'gps':1.}),('current_0.08',{'current':(.08,0)}),('missing_20pct',{'missing':.2})]:
    s=Simulation(seed=11,**kw);s.run(); n=np.array(s.nav)
    rob.append(dict(case=case,completion=s.index/len(s.wps),cross_rmse=M.cross_rmse(n,s.wps),cross_rmse_measured=M.cross_rmse_measured(n,s.wps),missing=float(np.isnan(np.array(s.rows)[:,3]).mean())))
faults={}
for fault in ['estop','link','battery','obstacle']:
    s=Simulation();s.command('AUTO')
    for _ in range(30):s.step()
    if fault=='estop':s.command(stop=True)
    if fault=='link':s.link=False
    if fault=='battery':s.battery=19
    if fault=='obstacle':s.obstacle=True
    initial=s.t
    for _ in range(20):
        s.step()
        if s.left==s.right==0:
            faults[fault]=round(s.t-initial,3);break
# Meaningful behavioral checks.
s=Simulation();s.command('AUTO');s.step();s.command('MANUAL',left=-1,right=1);s.step();assert (s.left,s.right)==(-1,1)
s.command(stop=True);s.command('AUTO');s.step();assert s.left==s.right==0 and s.estop
assert all(v<=1.2 for v in faults.values())
assert sim.index==len(sim.wps)
assert np.max(np.abs(nav[:,-2:]))<=5+1e-9
summary=dict(environment={'python':platform.python_version(),'numpy':np.__version__,'sklearn':sklearn.__version__},
 navigation={'completed':sim.index,'total':len(sim.wps),'finish_time':float(nav[np.where(nav[:,6]==len(sim.wps))[0][0],0]),'cross_rmse':M.cross_rmse(nav,sim.wps),'cross_rmse_measured':M.cross_rmse_measured(nav,sim.wps),'arrival_errors':sim.arrivals},
 ai=ai,maps=maps,robustness=rob,fault_response_seconds=faults,
 comparison=rates.to_dict(),seed_count=20,checks='5 behavioral assertions passed')
(OUT/'summary.json').write_text(json.dumps(summary,indent=2))
print(json.dumps(summary,indent=2))
