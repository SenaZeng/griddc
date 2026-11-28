src = r'''
import numpy as np, pandas as pd, pickle
from scipy.optimize import linprog
dd=pickle.load(open('coef.pkl','rb')); res=dd['res']; Lsum=dd['Lsum']; P=dd['P']
lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
bids=list(lim.branch_id); nb=len(bids)
norm=lim.normal_mw.values; emer=lim.emergency_mw.values
rows=[]
for j in range(nb): rows.append((res['base']['c0'][j],res['base']['cL'][j],res['base']['cx'][j],norm[j],'base',j))
for k,name in enumerate(bids):
    if name not in res: continue
    for j in range(nb):
        if j==k: continue
        rows.append((res[name]['c0'][j],res[name]['cL'][j],res[name]['cx'][j],emer[j],name,j))
MARG=1e-3
lo=np.full(168,-1e9); hi=np.full(168,1e9)
for t in range(168):
    L=lp.h.values[t]*Lsum
    for (c0,cL,cx,lm,name,j) in rows:
        a=c0+cL*L; b=cx; lm2=lm-MARG
        if abs(b)<1e-12:
            assert abs(a)<=lm2+1e-9, (t,name,j,a,lm2)
        else:
            x1=(-lm2-a)/b; x2=(lm2-a)/b
            lo[t]=max(lo[t],min(x1,x2)); hi[t]=min(hi[t],max(x1,x2))
print('hi-P min', (hi-P).min(), 'lo-P max', (lo-P).max(), 'all feasible:', bool(np.all(lo<=hi)))
np.save('lo_m.npy',lo); np.save('hi_m.npy',hi)
T=168; phi=0.3; rho=0.15; D=6
c=np.zeros(2*T); c[:T]=1.0
A=[];bb=[]
for t in range(T):
    row=np.zeros(2*T); row[t]=-1; row[T+t]=1; A.append(row); bb.append(hi[t]-P)
    row=np.zeros(2*T); row[t]=1; row[T+t]=-1; A.append(row); bb.append(P-lo[t])
    row=np.zeros(2*T); row[T:T+t+1]=1; row[0:t+1]-=1; A.append(row); bb.append(0)
    if t-D>=0:
        row=np.zeros(2*T); row[0:t-D+1]=1; row[T:T+t+1]=-1; A.append(row); bb.append(0)
Aeq=np.zeros((1,2*T)); Aeq[0,:T]=1; Aeq[0,T:]=-1
bounds=[(0,phi*P)]*T+[(0,rho*P)]*T
sol=linprog(c,A_ub=np.array(A),b_ub=np.array(bb),A_eq=Aeq,b_eq=[0],bounds=bounds,method='highs')
print(sol.status, sol.fun)
d=sol.x[:T]; rr=sol.x[T:]
x=P-d+rr
print('sum d',d.sum(),'x-P min/max',(x-P).min(),(x-P).max())
print('max viol hi', np.max(x-hi), 'max viol lo', np.max(lo-x))
np.save('d_m.npy',d); np.save('r_m.npy',rr); np.save('x_m.npy',x)
'''
open('lp3.py','w').write(src); exec(compile(src,'lp3.py','exec'))
