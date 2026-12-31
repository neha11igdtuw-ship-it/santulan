"""Simulated feeders, move optimiser and heat model.
All data here is SIMULATED. Seeds fixed, many random feeders, no cherry-picking."""
import numpy as np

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
    common = 230*(1+.015*np.sin(2*np.pi*(h-4)/24))+r.normal(0,.8,T)
    src = np.stack([common+r.normal(0,.5,T) for _ in range(3)],1)
    # Shared neutral (same resistance as a phase wire): load on one phase also shifts the other two.
    M = np.minimum.outer(dist,dist); same = phase[:,None]==phase[None,:]
    V = src[:,phase]-I@(M*Rseg*(same+np.where(same,1,-.5))).T-I*Rsrv
    # meter error: class-1-like gain error, noise, 0.1 V rounding, 2% missing
    Vm = V*(1+r.normal(0,.004,n))+r.normal(0,.25,V.shape); Vm = np.round(Vm,1)
    Vm[r.random(V.shape)<.02] = np.nan
    ref = src-np.stack([I[:,phase==p].sum(1) for p in range(3)],1)*.01+r.normal(0,.25,(T,3))
    return phase, I, Vm, ref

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

def hotspot(L, amb):
    """Hot-spot of the most loaded phase, using the IEC 60076-7 equation form with ONAN distribution values.
    L = per-unit load of the three phases. The shared oil is heated by the losses of all three phases,
    while the winding-to-oil rise follows the most loaded phase alone."""
    R,x,y,dTo,Hg,tau = 5,.8,1.6,55,23,180.0
    K = L[:,np.quantile(L,.99,axis=0).argmax()]; K2 = (L**2).mean(1)
    rise = lambda k2: dTo*((1+R*k2)/(1+R))**x
    top = np.empty(len(L)); th = rise(K2[0])
    for t in range(len(L)):
        th += (rise(K2[t])-th)*(1-np.exp(-15/tau)); top[t]=th
    return amb+top+Hg*K**y

def peak(I, ph): return float(np.quantile(phases(I,ph),.99,axis=0).max()/IR*100)

def plan(I, est, k=5, act_above=100, min_gain=5):
    """Issue moves only when a phase is over its limit AND the plan is predicted to cut the peak meaningfully."""
    before = peak(I,est)
    if before <= act_above: return []
    new, moves = rebalance(I,est,k)
    return moves if before-peak(I,new) >= min_gain else []
