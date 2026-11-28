src = r'''
import numpy as np, pandas as pd, pickle, json
from scipy.optimize import linprog
dd=pickle.load(open('coef.pkl','rb')); res=dd['res']; Lsum=dd['Lsum']; P=dd['P']
lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
bids=list(lim.branch_id); nb=len(bids); norm=lim.normal_mw.values; emer=lim.emergency_mw.values
lo=np.load('lo_m.npy'); hi=np.load('hi_m.npy'); T=168; D=6; phi=0.3; rho=0.15
c=np.zeros(2*T); c[:T]=1.0
A=[];bb=[]
for t in range(T):
    row=np.zeros(2*T); row[t]=-1; row[T+t]=1; A.append(row); bb.append(hi[t]-P)
    row=np.zeros(2*T); row[t]=1; row[T+t]=-1; A.append(row); bb.append(P-lo[t])
    row=np.zeros(2*T); row[T:T+t+1]=1; row[0:t+1]-=1; A.append(row); bb.append(0.0)
    if t-D>=0:
        row=np.zeros(2*T); row[0:t-D+1]=1; row[T:T+t+1]=-1; A.append(row); bb.append(0.0)
Aeq=np.zeros((1,2*T)); Aeq[0,:T]=1; Aeq[0,T:]=-1
sol=linprog(c,A_ub=np.array(A),b_ub=np.array(bb),A_eq=Aeq,b_eq=[0],bounds=[(0,phi*P)]*T+[(0,rho*P)]*T,method='highs',
            options=dict(primal_feasibility_tolerance=1e-10, dual_feasibility_tolerance=1e-10))
d=sol.x[:T].copy(); r=sol.x[T:].copy()
# clip tiny negatives from solver noise
d=np.maximum(d,0.0); r=np.maximum(r,0.0)
delta=np.cumsum(d)[-1]-np.cumsum(r)[-1]
r[-1]+=delta
C=np.cumsum(d); R=np.cumsum(r); x=P-d+r
print('sum d',repr(d.sum()),'end',C[-1]-R[-1])
print('winA min',min(R[t]-(C[t-6] if t-6>=0 else 0) for t in range(T)))
print('winB min',np.min(C-R),'x-hi max',np.max(x-hi),'d ok',d.max()<=phi*P, 'r ok', r.max()<=rho*P, 'x min',x.min())
json.dump({'d':[float(v) for v in d],'r':[float(v) for v in r]}, open('answer.json','w'))
np.save('d_final.npy',d); np.save('r_final.npy',r)
print(open('answer.json').read()[:300])
'''
open('fin3.py','w').write(src); exec(compile(src,'fin3.py','exec'))
