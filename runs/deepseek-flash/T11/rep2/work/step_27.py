import numpy as np, pandas as pd, pickle, scipy.optimize as sopt
M=pickle.load(open('model.pkl','rb')); P0=M['P0']; Ps=M['Ps']; nl=M['nl']; nb=M['nb']
import pandapower as pp
net=pp.from_json('network.json')
L=np.zeros(nb)
for row in net.load.itertuples(): L[int(row.bus)]+=row.p_mw
gens=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
Pmax=gens.groupby('bus').p_max_mw.sum(); alpha=np.zeros(nb)
for bus,v in Pmax.items(): alpha[int(bus)]=v
L0=L.sum(); alpha/=alpha.sum()
e6=np.zeros(nb); e6[6]=1.0
a0=P0@(alpha*L0-L); c0=P0@(alpha-e6)
cases={'base':(np.arange(nl),a0,c0,lim.normal_mw.values)}
for k in Ps:
    bsel=np.array([i for i in range(nl) if i!=k])
    cases[k]=(bsel, Ps[k]@(alpha*L0-L), Ps[k]@(alpha-e6), lim.emergency_mw.values[bsel])
pickle.dump(cases,open('cases.pkl','wb'))
P=158.4; eps=0.02
def hibound(h):
    hi=1.15*P
    for key,(rows,a,c,lm) in cases.items():
        A=h*np.asarray(a); Cc=np.asarray(c); Lm=np.asarray(lm)-eps
        up=(Lm-A)/Cc; dn=(-Lm-A)/Cc
        hi_c=np.where(Cc>0,up,dn); lo_c=np.where(Cc>0,dn,up)
        m=np.abs(Cc)<1e-12
        if m.any():
            assert (np.abs(A[m])<=Lm[m]).all(), (key, A[m], Lm[m])
            hi_c[m]=np.inf; lo_c[m]=-np.inf
        hi=min(hi,hi_c.min())
        if lo_c.max()>0.7*P: print("lo>0.7P",key,h,lo_c.max())
    return hi
hi=np.array([hibound(h) for h in lp.h.values])
s=P-hi
print("sum s",s.sum(), "sum pos", s[s>0].sum())
T=168; nd=2*T
A=[];b=[]
for t in range(T):
    row=np.zeros(nd); row[t]=-1; row[T+t]=1; A.append(row); b.append(-s[t])
for t in range(T):
    row=np.zeros(nd); row[T:T+t+1]=1; row[:t+1]-=1; A.append(row); b.append(0)
for t in range(T):
    k=max(0,t-5); row=np.zeros(nd); row[:k]+=1; row[T:T+t+1]-=1; A.append(row); b.append(0)
Ae=np.zeros((1,nd)); Ae[0,:T]=-1; Ae[0,T:]=1
res=sopt.linprog(np.r_[np.ones(T),np.zeros(T)], A_ub=np.array(A), b_ub=np.array(b), A_eq=Ae, b_eq=[0],
                 bounds=[(0,0.3*P)]*T+[(0,0.15*P)]*T, method='highs')
print(res.status,res.fun)
d=res.x[:T]; r=res.x[T:]
np.save('s2.npy',s); np.save('hi2.npy',hi); np.save('d_raw.npy',d); np.save('r_raw.npy',r)
print("checks: sum d",d.sum(),"sum r",r.sum(),"min(d-r-s)",(d-r-s).min())
print("max Pdc",(P-d+r).max(),"min Pdc",(P-d+r).min(), "hi check", ((P-d+r)<=hi+1e-9).all())