import numpy as np, pandas as pd, pickle, json
cases=pickle.load(open('cases.pkl','rb'))
d=np.round(np.load('d_raw.npy'),9); r=np.round(np.load('r_raw.npy'),9)
d[d<1e-12]=0; r[r<1e-12]=0
P=158.4; T=168; h=pd.read_csv('load_profile.csv').h.values; Pdc=P-d+r
worst=max((np.abs(h[t]*np.asarray(a)+Pdc[t]*np.asarray(c))-lm).max() for t in range(T) for (rows,a,c,lm) in cases.values())
C=np.cumsum(d); R=np.cumsum(r)
low=min(R[t]-(C[t-6] if t>=6 else 0.0) for t in range(T)); high=max(R[t]-C[t] for t in range(T))
print("max flow excess:",worst,"min low-slack:",low,"max high-slack:",high,"end:",R[-1]-C[-1])
print("d range",d.min(),d.max(),"r range",r.min(),r.max(),"Pdc range",Pdc.min(),Pdc.max(),"sum d",d.sum())
assert worst<0 and low>-1e-9 and high<1e-9 and abs(R[-1]-C[-1])<1e-9 and d.max()<=0.3*P and r.max()<=0.15*P
json.dump({"d":[float(x) for x in d],"r":[float(x) for x in r]}, open('answer.json','w'))
print(len(json.load(open('answer.json'))['d']))