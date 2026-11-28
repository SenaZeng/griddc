import numpy as np, pandas as pd, scipy.sparse as sp
from scipy.optimize import linprog
import pandapower as pp
A=np.load('A.npy')
net = pp.from_json('network.json')
lim = pd.read_csv('limits.csv'); gen=pd.read_csv('generators.csv'); lp=pd.read_csv('load_profile.csv')
nb=len(net.bus); T=len(lp); h=lp.h.values
D1=net.load.p_mw.sum()
load0=np.zeros(nb); 
for b,v in zip(net.load.bus, net.load.p_mw): load0[b]+=v
S=np.zeros(nb)
for b,v in zip(gen.bus, gen.p_max_mw): S[b]+=v
alpha=S/S.sum()
A1=A@(alpha*D1-load0); B1=A@(alpha-(np.arange(nb)==0))
L=lim.normal_mw.values; nbr=len(L)
iP=0; iD=1; iR=1+T; nv=1+2*T
rows=[];cols=[];vals=[];rhs=[];rn=0
def add(rowidx, colidx, val, b):
    global rn
    for c,v in zip(colidx,val):
        rows.append(rn); cols.append(c); vals.append(v)
    rhs.append(b); rn+=1
# d_t - 0.3P <= 0 ; r_t - 0.15P <= 0
for t in range(T):
    add(None,[iP,iD+t],[ -0.3, 1.0],0.0)
for t in range(T):
    add(None,[iP,iR+t],[-0.15, 1.0],0.0)
# R(t) - C(t-6) >= 0  -> -R(t)+C(t-6) <= 0
for t in range(T):
    ci=[iR+s for s in range(t+1)]; cv=[-1.0]*(t+1)
    if t-6>=0:
        ci+= [iD+s for s in range(t-6+1)]; cv+=[1.0]*(t-6+1)
    add(None,ci,cv,0.0)
# C(t)-R(t)>=0 -> R(t)-C(t) <= 0
for t in range(T):
    ci=[iD+s for s in range(t+1)]+[iR+s for s in range(t+1)]
    cv=[1.0]*(t+1)+[-1.0]*(t+1)
    add(None,ci,cv,0.0)
# sum d - sum r = 0
add(None,[iD+t for t in range(T)]+[iR+t for t in range(T)],[1.0]*T+[-1.0]*T,0.0)
eq_end=rn  # first eq row
# flow constraints: (P - d + r)*B1_i + h_t*A1_i <= L_i  => (P-d+r) coefficient: B1[i] on P, -B1[i] on d_t, +B1[i] on r_t
for i in range(nbr):
    for t in range(T):
        b0=h[t]*A1[i]
        add(None,[iP,iD+t,iR+t],[B1[i],-B1[i],B1[i]], L[i]-b0)
        add(None,[iP,iD+t,iR+t],[-B1[i],B1[i],-B1[i]], L[i]+b0)
Asp=sp.csr_matrix((vals,(rows,cols)),shape=(rn,nv))
b=np.array(rhs)
c=np.zeros(nv); c[iP]=-1.0
eqi=np.array([eq_end])
res=linprog(c,A_ub=Asp,b_ub=b,A_eq=Asp[eqi],b_eq=b[eqi],bounds=[(0,None)]*nv,method='highs')
print(res.status,res.message, -res.fun)
np.save('lpP.npy', np.array([-res.fun]))
x=res.x
np.save('lpx.npy', x)
print('P',x[iP],'d sum',x[1:1+T].sum(),'r sum',x[1+T:].sum())
