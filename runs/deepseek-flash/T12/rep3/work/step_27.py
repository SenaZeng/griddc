import subprocess
code = r'''
import numpy as np, pandas as pd, pickle
from scipy.optimize import linprog
P=157.3; T=168; rho=0.15; D=6
iv=pickle.load(open('intervals.pkl','rb')); LO,HI=iv['LO'],iv['HI']
n=2*T+1
def solve(phi=None):
    A=[];b=[]
    for t in range(T):
        row=np.zeros(n); row[t]=1.0; row[-1]=-P
        A.append(row); b.append(0.0)
        row=np.zeros(n); row[t]=1.0; row[T+t]=-1.0
        A.append(row); b.append(P-LO[t])
        row=np.zeros(n); row[t]=-1.0; row[T+t]=1.0
        A.append(row); b.append(HI[t]-P)
        row=np.zeros(n); row[T:T+t+1]=1.0; row[0:t+1]=-1.0
        A.append(row); b.append(0.0)
        row=np.zeros(n); row[0:max(t+1-D,0)]=1.0; row[T:T+t+1]=-1.0
        A.append(row); b.append(0.0)
    Aeq=np.zeros((1,n)); Aeq[0,T:2*T]=1.0; Aeq[0,0:T]=-1.0
    A=np.array(A); b=np.array(b)
    if phi is None:
        c=np.zeros(n); c[-1]=1.0
        bounds=[(0,None)]*T+[(0,rho*P)]*T+[(0,None)]
        res=linprog(c,A_ub=A,b_ub=b,A_eq=Aeq,b_eq=[0.0],bounds=bounds,method='highs')
        return res
    else:
        c=np.zeros(n)
        bounds=[(0,phi*P)]*T+[(0,rho*P)]*T+[(phi,phi)]
        res=linprog(c,A_ub=A,b_ub=b,A_eq=Aeq,b_eq=[0.0],bounds=bounds,method='highs')
        return res
res=solve(); phi=res.x[-1]; print('phi*',repr(phi))
for f in [0.999,1.001,0.99]:
    r2=solve(phi*f); print(f, r2.status, r2.message[:60])
x=res.x; d=x[:T]; r=x[T:2*T]; DC=P-d+r
print('d nonzero hours',np.where(d>1e-9)[0]+1)
print('max d',d.max())
print('r nonzero hours', np.where(r>1e-9)[0]+1)
print('HI at those hours', np.round(HI[np.argmax(d)],3), 'hour', np.argmax(d)+1)
# tightness diagnostics
print('slack HI-P+r-d at argmax d', HI[np.argmax(d)]-P-d[np.argmax(d)]+r[np.argmax(d)])
pickle.dump(dict(d=d,r=r,DC=DC,phi=phi),open('solution.pkl','wb'))
'''
open('lp2.py','w').write(code)
r=subprocess.run(['python','lp2.py'],capture_output=True,text=True); print(r.stdout, r.stderr[-2500:])
