"""Builds the data behind prototype.html. Two feeders get very noisy readings to show the quality gate at work."""
import numpy as np, json
from v2 import *
D=[]
for n,s in enumerate(range(9200,9224)):
    ph,I,V,ref=feeder(s); V,ref=degrade(V,ref,CASES[3 if n in (4,15) else 1],np.random.default_rng(s+77777)); g=gate(V,ref)
    e=refine(V,ref); mv=plan(I,e) if g>=.9 else []; new=ph.copy(); jobs=[]
    for i,q in mv:
        if e[i]==ph[i]: jobs.append({'m':f'M-{n+1:03d}{i:02d}','f':int(ph[i]),'t':int(q)}); new[i]=q
    h=(np.arange(T)%STEP)/4; amb=34+6*np.sin(2*np.pi*(h-9)/24)
    def st(x):
        L=phases(I,x)/IR; day=np.quantile(L.reshape(14,24,4,3).transpose(0,2,1,3).reshape(56,24,3),.9,axis=0)*100
        return {'pk':[round(float(v)*100) for v in np.quantile(L,.99,axis=0)],'hot':round(float(np.quantile(hotspot(L,amb),.99))),'day':np.round(day,1).tolist()}
    D.append({'id':f'DT-{n+1:03d}','gate':round(g*100),'before':st(ph),'after':st(new),'jobs':jobs})
D.sort(key=lambda d:-d['before']['hot']); json.dump(D,open('proto.json','w'))
for d in D: print(d['id'],d['gate'],d['before']['pk'],d['after']['pk'],d['before']['hot'],d['after']['hot'],len(d['jobs']))
