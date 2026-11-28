import subprocess
code = r'''
import numpy as np, pandas as pd, pickle
from scipy.optimize import linprog
P=157.3; T=168; rho=0.15; D=6
h=pd.read_csv('load_profile.csv').h.values
iv=pickle.load(open('intervals.pkl','rb')); LO,HI=iv['LO'],iv['HI']
n=2*T+1
def solve(phi=None):
    A=[];b=[]
    for t in range(T):
        row=np.zeros(n); row[t]=1.0; row[-1]=-P
        A.append(row); b.append(0.0)      # d_t <= P*phi
        row=np.zeros(n); row[t]=1.0; row[T+t]=-1.0
        A.append(row); b.append(P-LO[t])  # d-r <= P-LO
        row=np.zeros(n); row[t]=-1.0; row[T+t]=1.0
        A.append(row); b.append(HI[t]-P)  # -d+r <= HI-P
        row=np.zeros(n)
        row[T:T+t+1]=1.0; row[0:t+1]=-1.0
        A.append(row); b.append(0.0)      # R(t)-C(t)<=0
        row=np.zeros(n)
        row[0:max(t+1-D,0)]=1.0; row[T:T+t+1]=-1.0
        A.append(row); b.append(0.0)      # C(t-D)-R(t)<=0
    Aeq=np.zeros((1,n)); Aeq[0,T:2*T]=1.0; Aeq[0,0:T]=-1.0
    c=np.zeros(n); c[-1]=1.0
    bounds=[(0,None)]*T+[(0,rho*P)]*T+[(0,None)]
    res=linprog(c,A_ub=np.array(A),b_ub=np.array(b),A_eq=Aeq,b_eq=[0.0],bounds=bounds,method='highs')
    return res
res=solve()
print(res.status,res.message)
print('phi* =',res.x[-1])
x=res.x
d=x[:T]; r=x[T:2*T]
print('max d',d.max(),'max r',r.max(),'sum d',d.sum(),'sum r',r.sum())
print('min HI-P', (HI-P).min())
print('check DC bounds violation',max((P-d+r-HI).max(), (LO-(P-d+r)).max()))
print('DC range',(P-d+r).min(),(P-d+r).max())
'''
open('lp.py','w').write(code)
r=subprocess.run(['python','lp.py'],capture_output=True,text=True); print(r.stdout, r.stderr[-2500:])
