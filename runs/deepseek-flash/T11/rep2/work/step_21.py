import numpy as np, pandas as pd, pickle
M=pickle.load(open('model.pkl','rb')); P0=M['P0']; Ps=M['Ps']; island=M['island']; nl=M['nl']; nb=M['nb']
net_pkl = None
import pandapower as pp
net=pp.from_json('network.json')
L=np.zeros(nb)
for r in net.load.itertuples(): L[int(r.bus)]+=r.p_mw
gens=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
Pmax=gens.groupby('bus').p_max_mw.sum()
alpha=np.zeros(nb)
for bus,v in Pmax.items(): alpha[int(bus)]=v
tot=Pmax.sum(); alpha/=tot
print("L0",L.sum(),"totpmax",tot, "alpha sum",alpha.sum())
L0=L.sum()
e6=np.zeros(nb); e6[6]=1.0
a0=P0@(alpha*L0-L); c0=P0@(alpha-e6)
cases={'base':(np.arange(nl), a0, c0, lim.normal_mw.values)}
for k in island: pass
for k in Ps:
    bsel=[i for i in range(nl) if i!=k]
    Pk=Ps[k]
    cases[k]=(np.array(bsel), Pk@(alpha*L0-L), Pk@(alpha-e6), lim.emergency_mw.values[bsel])
P=158.4; Plo=0.7*P; Phi=1.15*P
def bounds(h, Pdc_rng=(Plo,Phi)):
    lo,hi=Pdc_rng
    for key,(rows,a,c,lm) in cases.items():
        for j in range(len(rows)):
            A=h*a[j]; C=c[j]; Lm=lm[j]
            if abs(C)<1e-12:
                if abs(A)>Lm+1e-9: return None
            else:
                u=(Lm-A)/C; v=(-Lm-A)/C
                if C>0: lo=max(lo,u); hi=min(hi,v)
                else: lo=max(lo,v); hi=min(hi,u)
    return (lo,hi)
res=[]
for h in lp.h.values:
    bd=bounds(h); res.append(bd)
resdf=pd.DataFrame(res,columns=['lo','hi']); resdf['h']=lp.h.values
print(resdf.describe())
print(resdf.head(30).to_string())
print("P=158.4 feasible all:", resdf.apply(lambda r: r.lo<=P<=r.hi, axis=1).all())
print("infeasible hours:", resdf.index[~((resdf.lo<=P)&(P<=resdf.hi))].tolist())
pickle.dump(dict(cases=cases),open('cases.pkl','wb'))