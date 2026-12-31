import numpy as np, json
from v2 import *
D=[]
for s in range(5000,5024):
    ph,I,V,ref=feeder(s); V,ref=degrade(V,ref,CASES[1],np.random.default_rng(s+77777)); g=gate(V,ref)
    e=refine(V,ref); _,mv=rebalance(I,e,5); new=ph.copy(); jobs=[]
    for i,q in mv:
        if e[i]==ph[i]: jobs.append({'m':f'M-{s%1000:03d}{i:02d}','f':int(ph[i]),'t':int(q)}); new[i]=q
    h=(np.arange(T)%STEP)/4; amb=34+6*np.sin(2*np.pi*(h-9)/24)
    def st(x):
        L=phases(I,x)/IR; pk=np.quantile(L,.99,axis=0); w=pk.argmax(); hs,_=hotspot(L[:,w],amb)
        day=np.quantile(L.reshape(14,STEP,3),.9,axis=0)[::4]*100
        return {'pk':[round(float(v)*100) for v in pk],'hot':round(float(np.quantile(hs,.99))),'day':np.round(day,1).tolist()}
    D.append({'id':f'DT-{s%1000+1:03d}','gate':round(g*100),'before':st(ph),'after':st(new),'jobs':jobs})
D.sort(key=lambda d:-max(d['before']['pk'])); json.dump(D,open('proto.json','w'))
for d in D[:4]+D[-3:]: print(d['id'],d['gate'],d['before']['pk'],d['after']['pk'],d['before']['hot'],d['after']['hot'],len(d['jobs']))
