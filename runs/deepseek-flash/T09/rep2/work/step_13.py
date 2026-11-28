import numpy as np, pandas as pd, scipy.sparse as sp
from scipy.optimize import linprog
import pandapower as pp
A=np.load('A.npy')
net = pp.from_json('network.json')
lim=pd.read_csv('limits.csv'); gen=pd.read_csv('generators.csv'); lp=pd.read_csv('load_profile.csv')
nb=len(net.bus); T=len(lp); h=lp.h.values
D1=net.load.p_mw.sum()
load0=np.zeros(nb)
for b,v in zip(net.load.bus,net.load.p_mw): load0[b]+=v
S=np.zeros(nb)
for b,v in zip(gen.bus,gen.p_max_mw): S[b]+=v
alpha=S/S.sum()
A1=A@(alpha*D1-load0); B1=A@(alpha-(np.arange(nb)==0))
L=lim.normal_mw.values; nbr=len(L)
iP=0; iD=1; iR=1+T; nv=1+2*T
rows=[];cols=[];vals=[];rhs=[];state={'r':0}
def add(colidx,val,b):
    r=state['r']
    for c,v in zip(colidx,val):
        rows.append(r); cols.append(c); vals.append(v)
    rhs.append(b); state['r']+=1
def Arow(): return state['r']-1
for t in range(T): add([iP,iD+t],[-0.3,1.0],0.0)      # d_t <= 0.3P
for t in range(T): add([iP,iR+t],[-0.15,1.0],0.0)     # r_t <= 0.15P
neq=[]
for t in range(T):                                    # R(t) >= C(t-6): -R(t)+C(t-6) <= 0
    ci=[iR+s for s in range(t+1)]; cv=[-1.0]*(t+1)
    if t-6>=0: ci+=[iD+s for s in range(t-6+1)]; cv+=[1.0]*(t-6+1)
    add(ci,cv,0.0)
for t in range(T):                                    # R(t) <= C(t): R(t)-C(t) <= 0
    ci=[iR+s for s in range(t+1)]+[iD+s for s in range(t+1)]
    cv=[1.0]*(t+1)+[-1.0]*(t+1)
    add(ci,cv,0.0)
add([iD+t for t in range(T)]+[iR+t for t in range(T)],[1.0]*T+[-1.0]*T,0.0)  # sum d = sum r
eqrow=Arow()
for i in range(nbr):
    for t in range(T):
        b0=h[t]*A1[i]
        add([iP,iD+t,iR+t],[B1[i],-B1[i],B1[i]], L[i]-b0)     # f <= L
        add([iP,iD+t,iR+t],[-B1[i],B1[i],-B1[i]], L[i]+b0)    # -f <= L
Asp=sp.csr_matrix((vals,(rows,cols)),shape=(state['r'],nv)); bub=np.array(rhs)
c=np.zeros(nv); c[iP]=-1.0
res=linprog(c,A_ub=Asp,b_ub=bub,A_eq=Asp[[eqrow]],b_eq=bub[[eqrow]],bounds=[(0,None)]*nv,method='highs')
print(res.status,res.message,'Pflex=',-res.fun)
x=res.x; P=x[0]; d=x[1:1+T]; r=x[1+T:]; u=P-d+r
print('u range',u.min(),u.max(),'bounds',0.7*P,1.15*P)
F=np.outer(A1,h)+np.outer(B1,u)
print('max violation', (np.abs(F)-L[:,None]).max())
C=np.cumsum(d); R=np.cumsum(r)
print('max backlog',(C-R).max(),'min R-C(t-6)', min(R[t]-(C[t-6] if t>=6 else 0) for t in range(T)))
np.save('xflex.npy',x)
np.save('Pflex.npy',np.array([P]))
print('d>1e-6 hours', np.round(d[d>1e-6],3), np.where(d>1e-6)[0]+1)
print('r>1e-6 hours', np.round(r[r>1e-6],3), np.where(r>1e-6)[0]+1)
