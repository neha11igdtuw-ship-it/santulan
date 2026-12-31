import numpy as np
from concurrent.futures import ProcessPoolExecutor
from v2 import *
def prep(V):
    m=np.isnan(V); X=V-np.nanmean(V,0); return np.where(m,0,X)
def var(V,ref,dom,common,wref,it=12):
    X=prep(V); Rf=ref-ref.mean(0)
    if dom=='d': X=np.diff(X,axis=0); Rf=np.diff(Rf,axis=0)
    if common:                                   # remove shared swing using the BALANCED mean of three phases
        c=Rf.mean(1,keepdims=True); X=X-c*((X*c).mean(0)/(c*c).mean()); Rf=Rf-c
    Z=z(X); zr=z(Rf); e=(Z.T@zr).argmax(1)
    for _ in range(it):
        s=np.empty((Z.shape[1],3))
        for p in range(3):
            own=e==p; g=(Z[:,own].sum(1)[:,None]-Z*own)/max(own.sum()-1,1)
            s[:,p]=(Z*z(g)).mean(0)+wref*(Z.T@zr[:,p])/len(Z)
        n=s.argmax(1)
        if (n==e).all(): break
        e=n
    return e
V_=[('d',0,1.),('d',0,.3),('d',1,1.),('d',1,3.),('l',0,1.),('l',1,1.),('l',1,3.)]
def f(a):
    s,k=a; ph,I,V,ref=feeder(s); V,ref=degrade(V,ref,CASES[k],np.random.default_rng(s+77777))
    return [(basic(V,ref)==ph).mean()]+[(var(V,ref,*v)==ph).mean() for v in V_]
if __name__=='__main__':
    print('basic',*V_)
    with ProcessPoolExecutor(6) as ex:
        for k in range(4): print(CASES[k][0],np.round(np.mean(list(ex.map(f,[(s,k) for s in range(60)],chunksize=5)),0)*100,1))
