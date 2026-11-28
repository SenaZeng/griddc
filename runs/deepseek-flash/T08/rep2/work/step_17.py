import numpy as np, pandas as pd, pickle
from scipy.optimize import linprog
M=pickle.load(open('model.pkl','rb'))
A=M['A']; c=M['c']; limits=M['limits']; pmax_bus=M['pmax_bus']; loads=M['loads']; Ltot0=M['Ltot0']; Gtot=M['Gtot']
prof=pd.read_csv('load_profile.csv'); hs=prof.h.values; T=24
nb=38
def basevec(h):
    p=np.zeros(24); p+=h*Ltot0/Gtot*pmax_bus
    for _,l in loads.iterrows(): p[int(l.bus)]-=h*l.p_mw
    return p
# vars: P, d(24), r(24)
n=1+2*T
cobj=np.zeros(n); cobj[0]=-1.0
Aub=[]; bub=[]
for t in range(T):
    a=A@basevec(hs[t])
    # +: a + c*(P - d + r) <= lim
    for l in range(nb):
        row=np.zeros(n); row[0]=c[l]; row[1+t]=-c[l]; row[1+T+t]=c[l]
        Aub.append(row); bub.append(limits[l]-a[l])
        Aub.append(-row); bub.append(limits[l]+a[l])
    # d_t - 0.3P <= 0 ; r_t - 0.15P <= 0
    row=np.zeros(n); row[0]=-0.3; row[1+t]=1.0; Aub.append(row); bub.append(0.0)
    row=np.zeros(n); row[0]=-0.15; row[1+T+t]=1.0; Aub.append(row); bub.append(0.0)
# cumulative: R(t) <= C(t)  -> sum_{k<=t} r_k - sum_{k<=t} d_k <= 0
# R(t) >= C(t-4) -> sum_{k<=t} r_k - sum_{k<=t-4} d_k >= 0
for t in range(T):
    row=np.zeros(n); row[1+T:1+T+t+1]=1.0; row[1:1+t+1]-=1.0; Aub.append(row); bub.append(0.0)
    row=np.zeros(n); row[1+T:1+T+t+1]=1.0
    k=t-4
    if k>=0: row[1:1+k+1]-=1.0
    Aub.append(-row); bub.append(0.0)
# final R(T)=C(T)
Aeq=np.zeros((1,n)); Aeq[0,1+T:1+T+T]=1.0; Aeq[0,1:1+T]=-1.0
res=linprog(cobj, A_ub=np.array(Aub), b_ub=np.array(bub), A_eq=Aeq, b_eq=[0.0],
            bounds=[(0,None)]+[(0,None)]*(2*T), method='highs')
print(res.status, res.message, res.fun)
x=res.x; P=x[0]
d=x[1:1+T]; r=x[1+T:]
print('P',P)
print('d',np.round(d,3))
print('r',np.round(r,3))
print('sum d',d.sum(),'sum r',r.sum())
# verify constraints in flows
maxviol=0
for t in range(T):
    f=A@(basevec(hs[t])+ (P-d[t]+r[t])*(pmax_bus/Gtot - (np.arange(24)==22)))
    maxviol=max(maxviol, np.max(np.abs(f)-limits))
print('max violation',maxviol)
pickle.dump({'P':P,'d':d,'r':r},open('sol.pkl','wb'))
