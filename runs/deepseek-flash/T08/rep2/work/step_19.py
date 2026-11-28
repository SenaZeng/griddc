import numpy as np, pandas as pd, pickle
from scipy.optimize import linprog
M=pickle.load(open('model.pkl','rb'))
A=M['A']; c=M['c']; limits=M['limits']; pmax_bus=M['pmax_bus']; loads=M['loads']; Ltot0=M['Ltot0']; Gtot=M['Gtot']
prof=pd.read_csv('load_profile.csv'); hs=prof.h.values; T=24; nb=38
def basevec(h):
    p=np.zeros(24); p+=h*Ltot0/Gtot*pmax_bus
    for _,l in loads.iterrows(): p[int(l.bus)]-=h*l.p_mw
    return p
def feasible(P):
    n=2*T; cobj=np.zeros(n)
    Aub=[];bub=[]
    for t in range(T):
        a=A@basevec(hs[t])
        for l in range(nb):
            row=np.zeros(n); row[t]=-c[l]; row[T+t]=c[l]
            Aub.append(row); bub.append(limits[l]-a[l]-c[l]*P)
            Aub.append(-row); bub.append(limits[l]+a[l]+c[l]*P)
    for t in range(T):
        row=np.zeros(n); row[t]=1.0; Aub.append(row); bub.append(0.3*P)
        row=np.zeros(n); row[T+t]=1.0; Aub.append(row); bub.append(0.15*P)
        row=np.zeros(n); row[T:T+t+1]=1.0; row[:t+1]-=1.0; Aub.append(row); bub.append(0.0)
        row=np.zeros(n); row[T:T+t+1]=1.0
        k=t-4
        if k>=0: row[:k+1]-=1.0
        Aub.append(-row); bub.append(0.0)
    Aeq=np.zeros((1,n)); Aeq[0,T:]=1.0; Aeq[0,:T]=-1.0
    r=linprog(cobj,A_ub=np.array(Aub),b_ub=np.array(bub),A_eq=Aeq,b_eq=[0],bounds=[(0,None)]*n,method='highs')
    return r.status==0
lo,hi=0.0,200.0
for _ in range(40):
    mid=(lo+hi)/2
    if feasible(mid): lo=mid
    else: hi=mid
print('bisection P',lo,hi)
a=A@basevec(1.0); print('binding branch hour18:', np.argmax(np.abs(a+c*77.776875)/limits), np.max(np.abs(a+c*77.776875)/limits))
a=A@basevec(0.99); print('hour17 binding branch:', np.argmax(np.abs(a+c*91.87611875000009)/limits))
