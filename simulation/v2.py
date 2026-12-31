"""Santulan v2: self-refining phase mapper, label-free quality gate, fair baselines. ALL DATA SIMULATED.
Method was tuned on seeds below 2000; everything reported here uses unseen seeds 9000+."""
import numpy as np, json, time
from concurrent.futures import ProcessPoolExecutor
from sim import feeder, plan, phases, hotspot, peak, IR, T, STEP
CASES=[('Clean',0,.1,1,.0),('Noisy',1.,.1,1,.10),('Very noisy',2.,1.,1,.20),('Very noisy, hourly',2.,1.,4,.20),('Noisy, 30 min',1.,.1,2,.10)]
def degrade(V,ref,c,r):
    _,nz,rd,ag,ms=c
    V=np.where(np.isnan(V),np.nanmedian(V,0),V)
    V=V.reshape(-1,ag,V.shape[1]).mean(1); ref=ref.reshape(-1,ag,3).mean(1)
    V=np.round((V+r.normal(0,nz,V.shape))/rd)*rd; ref=np.round((ref+r.normal(0,nz,ref.shape))/rd)*rd
    V[r.random(V.shape)<ms]=np.nan
    return V,ref
def z(a): a=a-a.mean(0); return a/(a.std(0)+1e-9)
def basic(V,ref):
    m=np.isnan(V); V=np.where(m,np.nanmedian(V,0),V); return (z(np.diff(V,axis=0)).T@z(np.diff(ref,axis=0))).argmax(1)
def refine(V,ref,it=12):
    """Remove the swing shared by all phases, then let each phase group's own average reinforce the noisy reference."""
    m=np.isnan(V); X=np.where(m,0,V-np.nanmean(V,0)); X=np.diff(X,axis=0); R=np.diff(ref,axis=0)
    c=R.mean(1,keepdims=True); X=X-c*((X*c).mean(0)/(c*c).mean()); R=R-c
    Z=z(X); zr=z(R); e=(Z.T@zr).argmax(1)
    for _ in range(it):
        s=np.empty((Z.shape[1],3))
        for p in range(3):
            own=e==p; g=(Z[:,own].sum(1)[:,None]-Z*own)/max(own.sum()-1,1)   # leave-one-out group mean
            s[:,p]=(Z*z(g)).mean(0)+(Z.T@zr[:,p])/len(Z)
        n=s.argmax(1)
        if (n==e).all(): break
        e=n
    return e
def gate(V,ref):
    h=len(V)//2; return (refine(V[:h],ref[:h])==refine(V[h:],ref[h:])).mean()
def stress(a):
    seed,k=a; ph,I,V,ref=feeder(seed); V,ref=degrade(V,ref,CASES[k],np.random.default_rng(seed+77777))
    return (basic(V,ref)==ph).mean(),(refine(V,ref)==ph).mean(),gate(V,ref)
def e2e(seed):
    ph,I,V,ref=feeder(seed); r=np.random.default_rng(seed+77777); V,ref=degrade(V,ref,CASES[1],r)
    e=refine(V,ref); mv=plan(I,e) if gate(V,ref)>=.9 else []
    new=ph.copy(); rnd=ph.copy(); used=0
    for i,q in mv:
        if e[i]==ph[i]: new[i]=q; used+=1                       # crew skips a home whose phase was mapped wrongly
    if mv:                                                       # baseline: same feeders, 5 random moves
        for i in r.choice(len(ph),5,replace=False): rnd[i]=r.choice([q for q in range(3) if q!=ph[i]])
    return peak(I,ph),peak(I,rnd),peak(I,new),used
if __name__=='__main__':
    t=time.time(); out={'cases':[]}
    with ProcessPoolExecutor(6) as ex:
        for k,c in enumerate(CASES):
            A=np.array(list(ex.map(stress,[(s,k) for s in range(9000,9100)],chunksize=5))); ok=A[:,2]>=.9
            out['cases'].append({'case':c[0],'basic':A[:,0].mean()*100,'refined':A[:,1].mean()*100,'issued':ok.mean()*100,'acc_issued':A[ok,1].mean()*100 if ok.any() else None})
        E=np.array(list(ex.map(e2e,range(9000,9200),chunksize=5)))
    out['e2e']={n:{'median':float(np.median(E[:,j])),'p90':float(np.quantile(E[:,j],.9)),'over':float((E[:,j]>100).mean()*100)} for j,n in enumerate(['before','random','santulan'])}
    out['e2e']['worse']=int((E[:,2]>E[:,0]).sum()); out['e2e']['moves']=float(E[E[:,3]>0,3].mean()); out['e2e']['jobs']=int((E[:,3]>0).sum())
    json.dump(out,open('v2.json','w'),indent=1); print(json.dumps(out,indent=1)); print(time.time()-t)
