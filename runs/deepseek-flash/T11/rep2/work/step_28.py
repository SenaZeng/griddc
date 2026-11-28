import numpy as np, pandas as pd, pickle, json
cases=pickle.load(open('cases.pkl','rb'))
d=np.load('d_raw.npy'); r=np.load('r_raw.npy'); lp=pd.read_csv('load_profile.csv')
T=168; P=158.4
d=np.round(d,6); r=np.round(r,6); d[d<1e-9]=0; r[r<1e-9]=0
h=lp.h.values; Pdc=P-d+r
worst=-1e9; worstinfo=None
for t in range(T):
    for key,(rows,a,c,lm) in cases.items():
        f=h[t]*a+Pdc[t]*c
        exc=(np.abs(f)-lm).max()
        if exc>worst: worst=exc; worstinfo=(t,key,abs(f).argmax())
print("max violation of limits:", worst, worstinfo)
# constraints check
C=np.cumsum(d); R=np.cumsum(r)
ok=[]
for t in range(T):
    k=t-6
    lo=C[k] if k>=0 else 0.0
    ok.append((lo-1e-9<=R[t]<=C[t]+1e-9))
print("cum ok:",all(ok), "R(T)=C(T):", abs(R[-1]-C[-1]))
print("d bounds", d.min(), d.max(), 0.3*P, "r bounds", r.min(), r.max(), 0.15*P)
print("Pdc>=0:", Pdc.min())
print("sum d", d.sum())
json.dump({"d":[float(x) for x in d],"r":[float(x) for x in r]}, open('answer.json','w'))
print(open('answer.json').read()[:200])
print("nonzero hours:", [(t,round(d[t],3),round(r[t],3)) for t in range(T) if d[t]>1e-9 or r[t]>1e-9][:40])