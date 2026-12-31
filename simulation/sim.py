"""Synthetic proof-of-concept: phase identification + rebalancing + IEC-style hot-spot.
All data here is SIMULATED. Seeds fixed, many random feeders, no cherry-picking."""
import numpy as np, json, sys
from concurrent.futures import ProcessPoolExecutor

DAYS, STEP = 14, 96            # 15-minute blocks
T = DAYS*STEP
KVA = 100.0                    # common Indian DT rating
IR = KVA*1000/(3*230.0)        # rated phase current

def feeder(seed, n=60, skew=(.5,.3,.2)):
    r = np.random.default_rng(seed)
    phase = r.choice(3, n, p=r.permutation(skew))
    h = (np.arange(T)%STEP)/4
    base = .25+.35*np.exp(-((h-7.5)/1.8)**2)+1.0*np.exp(-((h-21)/2.8)**2)+.45*np.exp(-((h-14.5)/2.5)**2)
    size = r.lognormal(0,.5,n)
    P = np.empty((T,n))
    for i in range(n):
        noise = np.exp(r.normal(0,.45,T)); sh = r.integers(-4,5)
        P[:,i] = size[i]*np.roll(base,sh)*noise
        on = r.random(T) < .03; P[:,i] += on*r.uniform(.5,2.0)
    P *= 82.0/P.sum(1).max()                      # peak total: 82 kW on a 100 kVA DT
    # three LV mains (one per phase); customers tapped along them
    dist = np.sort(r.uniform(.05,1,n))
    I = P*1000/(230*.95)
    Rseg, Rsrv = .10, .05                          # ohm full main, ohm service drop
    V = np.empty((T,n)); common = 230*(1+.015*np.sin(2*np.pi*(h-4)/24))+r.normal(0,.8,T)
    ph_src = [common+r.normal(0,.5,T) for _ in range(3)]
    for p in range(3):
        idx = np.where(phase==p)[0]
        if len(idx)==0: continue
        M = np.minimum.outer(dist[idx],dist[idx])*Rseg
        V[:,idx] = ph_src[p][:,None]-I[:,idx]@M-I[:,idx]*Rsrv
    # meter error: class-1-like gain error, noise, 0.1 V rounding, 2% missing
    Vm = V*(1+r.normal(0,.004,n))+r.normal(0,.25,V.shape); Vm = np.round(Vm,1)
    Vm[r.random(V.shape)<.02] = np.nan
    ref = np.stack([ph_src[p]-(I[:,phase==p].sum(1))*.01 for p in range(3)],1)+r.normal(0,.25,(T,3))
    return phase, I, Vm, ref

def identify(Vm, ref):
    """Correlate changes in each meter's voltage with the DT meter's three phase voltages."""
    V = np.where(np.isnan(Vm), np.nanmedian(Vm,0), Vm)
    dV, dR = np.diff(V,axis=0), np.diff(ref,axis=0)
    dV = dV-dV.mean(1,keepdims=True)*0
    a = (dV-dV.mean(0))/dV.std(0); b = (dR-dR.mean(0))/dR.std(0)
    C = a.T@b/len(a)
    s = np.sort(C,1)
    return C.argmax(1), s[:,2]-s[:,1]

def phases(I,ph): return np.stack([I[:,ph==p].sum(1) for p in range(3)],1)

def rebalance(I, ph, k):
    """Greedy: move at most k customers, each step minimising mean-square phase spread at peak hours."""
    ph = ph.copy(); tot = I.sum(1); W = I[tot>np.quantile(tot,.8)]
    moves=[]
    for _ in range(k):
        L = phases(W,ph); best=(((L-L.mean(1,keepdims=True))**2).mean(),None)
        for i in range(I.shape[1]):
            for q in range(3):
                if q==ph[i]: continue
                M=L.copy(); M[:,ph[i]]-=W[:,i]; M[:,q]+=W[:,i]
                c=((M-M.mean(1,keepdims=True))**2).mean()
                if c<best[0]*.995: best=(c,(i,q))
        if best[1] is None: break
        ph[best[1][0]]=best[1][1]; moves.append(best[1])
    return ph, moves

def hotspot(load, amb):
    """IEC 60076-7 steady-state form with first-order oil lag, ONAN distribution values."""
    R,x,y,dTo,H_g,tau = 5,.8,1.6,55,23,180.0
    top = np.empty(len(load)); th=dTo*((1+R*load[0]**2)/(1+R))**x
    for t,K in enumerate(load):
        th += (dTo*((1+R*K*K)/(1+R))**x-th)*(1-np.exp(-15/tau)); top[t]=th
    hs = amb+top+H_g*load**y
    return hs, 2**((hs-98)/6)

def one(seed):
    ph,I,Vm,ref = feeder(seed)
    est,_ = identify(Vm,ref)
    acc = (est==ph).mean()
    _,moves = rebalance(I,est,5)               # plan made on ESTIMATED phases ...
    new = ph.copy()
    for i,q in moves:                           # crew confirms true phase on site, moves to q
        new[i]=q
    h=(np.arange(T)%STEP)/4; amb=34+6*np.sin(2*np.pi*(h-9)/24)
    out={'acc':acc,'moves':len(moves)}
    for nm,pp in(('before',ph),('after',new)):
        L=phases(I,pp); worst=L.max(1)/IR
        pk=np.quantile(L,.99,axis=0)
        w=L.sum(0).argmax() if 0 else pk.argmax()
        hs,V=hotspot(L[:,w]/IR,amb)
        out[nm]={'worst_peak':float(pk.max()/IR*100),'hot':float(np.quantile(hs,.99)),'age':float(V.mean()),
                 'ph':[float(v/IR*100) for v in pk],
                 'imb':float(np.mean((L.max(1)-L.mean(1))/L.mean(1))*100)}
    return out

if __name__=='__main__':
    with ProcessPoolExecutor(6) as ex: R=list(ex.map(one,range(200)))
    g=lambda f:np.array([f(r) for r in R])
    q=lambda a:[round(float(v),2) for v in np.quantile(a,[.1,.5,.9])]
    s={'n_feeders':len(R),'acc_mean':float(g(lambda r:r['acc']).mean()),'acc_q':q(g(lambda r:r['acc'])),
       'moves':q(g(lambda r:r['moves']))}
    for k in('worst_peak','hot','age','imb'):
        s[k]={'before':q(g(lambda r:r['before'][k])),'after':q(g(lambda r:r['after'][k]))}
    s['age_ratio']=q(g(lambda r:r['before']['age']/r['after']['age']))
    s['overloaded']={w:float((g(lambda r:r[w]['worst_peak'])>100).mean()*100) for w in('before','after')}
    s['worse']=int((g(lambda r:r['after']['worst_peak']-r['before']['worst_peak'])>0).sum())
    wp=g(lambda r:r['before']['worst_peak']); m=int(np.argsort(wp)[len(wp)//2])
    s['median_feeder']={'seed':m,**R[m]}
    json.dump(s,open('sim.json','w'),indent=1); print(json.dumps(s))
