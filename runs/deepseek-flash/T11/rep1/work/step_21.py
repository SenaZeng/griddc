src = r'''
import numpy as np, pandas as pd, pickle
from scipy.optimize import linprog
dd=pickle.load(open('coef.pkl','rb')); res=dd['res']; Lsum=dd['Lsum']; P=dd['P']
lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
lo=np.load('lo_m.npy'); hi=np.load('hi_m.npy'); T=168; D=6; phi=0.3; rho=0.15
def solve(Aset=(), Bset=(), delta=0.0):
    c=np.zeros(2*T); c[:T]=1.0
    A=[];bb=[]
    for t in range(T):
        row=np.zeros(2*T); row[t]=-1; row[T+t]=1; A.append(row); bb.append(hi[t]-P)
        row=np.zeros(2*T); row[t]=1; row[T+t]=-1; A.append(row); bb.append(P-lo[t])
        row=np.zeros(2*T); row[T:T+t+1]=1; row[0:t+1]-=1; A.append(row)
        bb.append(-delta if t in Bset else 0.0)
        if t-D>=0:
            row=np.zeros(2*T); row[0:t-D+1]=1; row[T:T+t+1]=-1; A.append(row)
            bb.append(-delta if t in Aset else 0.0)
    Aeq=np.zeros((1,2*T)); Aeq[0,:T]=1; Aeq[0,T:]=-1
    bounds=[(0,phi*P)]*T+[(0,rho*P)]*T
    return linprog(c,A_ub=np.array(A),b_ub=np.array(bb),A_eq=Aeq,b_eq=[0],bounds=bounds,method='highs')
s0=solve(); d0=s0.x[:T]; r0=s0.x[T:]
C0=np.cumsum(d0); R0=np.cumsum(r0)
print('base obj',s0.fun)
Aset=set(t for t in range(T) if t-D>=0 and C0[t-D]>1e-6)
Bset=set(t for t in range(T) if C0[t]>1e-6)
for dl in [1e-6,3e-6,1e-5,3e-5,1e-4]:
    s=solve(Aset,Bset,dl); print(dl, s.status, s.fun)
'''
open('lp6.py','w').write(src); exec(compile(src,'lp6.py','exec'))
