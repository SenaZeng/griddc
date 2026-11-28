src = r'''
import numpy as np, pandas as pd, pickle, json
from scipy.optimize import linprog
dd=pickle.load(open('coef.pkl','rb')); res=dd['res']; Lsum=dd['Lsum']; P=dd['P']
lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
lo=np.load('lo_m.npy'); hi=np.load('hi_m.npy'); T=168; D=6; phi=0.3; rho=0.15
def solve(eps_w):
    c=np.zeros(2*T); c[:T]=1.0
    A=[];bb=[]
    for t in range(T):
        row=np.zeros(2*T); row[t]=-1; row[T+t]=1; A.append(row); bb.append(hi[t]-P)
        row=np.zeros(2*T); row[t]=1; row[T+t]=-1; A.append(row); bb.append(P-lo[t])
        # R(t) - C(t) <= 0
        row=np.zeros(2*T); row[T:T+t+1]=1; row[0:t+1]-=1; A.append(row); bb.append(-eps_w)
        if t-D>=0:
            row=np.zeros(2*T); row[0:t-D+1]=1; row[T:T+t+1]=-1; A.append(row); bb.append(-eps_w)
    Aeq=np.zeros((1,2*T)); Aeq[0,:T]=1; Aeq[0,T:]=-1
    bounds=[(0,phi*P)]*T+[(0,rho*P)]*T
    return linprog(c,A_ub=np.array(A),b_ub=np.array(bb),A_eq=Aeq,b_eq=[0],bounds=bounds,method='highs')
for eps in [1e-4,1e-3,1e-2]:
    s=solve(eps); print('eps',eps,'status',s.status,'obj',s.fun)
s=solve(1e-3)
d=s.x[:T]; r=s.x[T:]
d=np.round(d,6); r=np.round(r,6)
Cd=Cc=None
import numpy as np
delta=np.cumsum(d)[-1]-np.cumsum(r)[-1]
print('delta',delta)
r[-1]=np.round(r[-1]+delta, 6)
print('after repair delta', np.cumsum(d)[-1]-np.cumsum(r)[-1])
x=P-d+r
np.save('d_f.npy',d); np.save('r_f.npy',r)
print('sum d', d.sum(), 'd max', d.max(), 'r max', r.max(), 'min r', r.min())
print('max x-hi', np.max(x-hi), 'max lo-x', np.max(lo-x))
'''
open('lp4.py','w').write(src); exec(compile(src,'lp4.py','exec'))
