src = r'''
import numpy as np, pandas as pd, pickle, json
from scipy.optimize import linprog
dd=pickle.load(open('coef.pkl','rb')); res=dd['res']; Lsum=dd['Lsum']; P=dd['P']
lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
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
opts=dict(primal_feasibility_tolerance=1e-11, dual_feasibility_tolerance=1e-11)
sol=linprog(c,A_ub=np.array(A),b_ub=np.array(bb),A_eq=Aeq,b_eq=[0],bounds=[(0,phi*P)]*T+[(0,rho*P)]*T,method='highs',options=opts)
print(sol.status, sol.fun)
def report(d,r,tag):
    C=np.cumsum(d); R=np.cumsum(r); x=P-d+r
    w1=min(R[t]-(C[t-6] if t-6>=0 else 0) for t in range(T))
    w2=np.min(C-R); w3=np.max(x-hi); w4=-d.min(); w5=d.max()-phi*P; w6=-r.min(); w7=r.max()-rho*P
    print(tag,'winA',w1,'winB',w2,'x>hi',w3,'dbounds',w4,w5,'rbounds',w6,w7, 'sum',d.sum(), 'end', C[-1]-R[-1])
    return w1,w2,w3
report(sol.x[:T],sol.x[T:],'raw')
d=np.round(sol.x[:T],12); r=np.round(sol.x[T:],12)
delta=np.cumsum(d)[-1]-np.cumsum(r)[-1]; print('delta',delta)
r[-1]+=delta
report(d,r,'round12')
np.save('d_h.npy',d); np.save('r_h.npy',r)
'''
open('fin2.py','w').write(src); exec(compile(src,'fin2.py','exec'))
