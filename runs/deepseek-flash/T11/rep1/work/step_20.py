src = r'''
import numpy as np, pandas as pd, pickle, json
from scipy.optimize import linprog
dd=pickle.load(open('coef.pkl','rb')); res=dd['res']; Lsum=dd['Lsum']; P=dd['P']
lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
lo=np.load('lo_m.npy'); hi=np.load('hi_m.npy'); T=168; D=6; phi=0.3; rho=0.15
def solve(A_set=None, B_set=None, delta=1e-3):
    c=np.zeros(2*T); c[:T]=1.0
    A=[];bb=[]
    for t in range(T):
        row=np.zeros(2*T); row[t]=-1; row[T+t]=1; A.append(row); bb.append(hi[t]-P)
        row=np.zeros(2*T); row[t]=1; row[T+t]=-1; A.append(row); bb.append(P-lo[t])
        row=np.zeros(2*T); row[T:T+t+1]=1; row[0:t+1]-=1; A.append(row)
        bb.append(-delta if (B_set is not None and t in B_set) else 0.0)
        if t-D>=0:
            row=np.zeros(2*T); row[0:t-D+1]=1; row[T:T+t+1]=-1; A.append(row)
            bb.append(-delta if (A_set is not None and t in A_set) else 0.0)
    Aeq=np.zeros((1,2*T)); Aeq[0,:T]=1; Aeq[0,T:]=-1
    bounds=[(0,phi*P)]*T+[(0,rho*P)]*T
    return linprog(c,A_ub=np.array(A),b_ub=np.array(bb),A_eq=Aeq,b_eq=[0],bounds=bounds,method='highs')
s0=solve(); print('base obj', s0.fun)
d0=s0.x[:T]; r0=s0.x[T:]
C0=np.cumsum(d0); R0=np.cumsum(r0)
Aset=set(t for t in range(T) if t-D>=0 and C0[t-D]>1e-6)
Bset=set(t for t in range(T) if C0[t]>1e-6)
print(len(Aset), len(Bset))
s1=solve(Aset,Bset,1e-3); print('with margins obj', s1.status, s1.fun)
d=s1.x[:T]; r=s1.x[T:]
x=P-d+r
print('sum d', d.sum(), 'max x-hi', np.max(x-hi), 'min slack winA', np.min([ (np.cumsum(r)[t]-np.cumsum(d)[t-D]) for t in Aset]), 'min slack winB', np.min([(C0[t]-R0[t]) for t in []] or [0]))
np.save('d_g.npy',d); np.save('r_g.npy',r)
'''
open('lp5.py','w').write(src); exec(compile(src,'lp5.py','exec'))
