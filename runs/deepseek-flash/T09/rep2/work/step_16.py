import numpy as np, pandas as pd, scipy.sparse as sp, pandapower as pp
from scipy.optimize import linprog
A=np.load('A.npy')
net=pp.from_json('network.json'); lim=pd.read_csv('limits.csv'); gen=pd.read_csv('generators.csv'); lp=pd.read_csv('load_profile.csv')
nb=len(net.bus); T=len(lp); h=lp.h.values
D1=net.load.p_mw.sum()
load0=np.zeros(nb)
for b,v in zip(net.load.bus,net.load.p_mw): load0[b]+=v
S=np.zeros(nb)
for b,v in zip(gen.bus,gen.p_max_mw): S[b]+=v
alpha=S/S.sum()
A1=A@(alpha*D1-load0); B1=A@(alpha-(np.arange(nb)==0))
L=lim.normal_mw.values; nbr=len(L)

def feas(P, verbose=False):
    iD=0; iR=T; nv=2*T
    rows=[];cols=[];vals=[];rhs=[];st=[0]
    def add(ci,cv,b):
        r=st[0]
        for c,v in zip(ci,cv): rows.append(r);cols.append(c);vals.append(v)
        rhs.append(b); st[0]+=1
    # d,r <= caps ; >=0 via bounds
    eqs=[]
    for t in range(T):
        ci=[iR+s for s in range(t+1)]; cv=[-1.0]*(t+1)
        if t-6>=0: ci+=[iD+s for s in range(t-6+1)]; cv+=[1.0]*(t-6+1)
        add(ci,cv,0.0)
    for t in range(T):
        add([iR+s for s in range(t+1)]+[iD+s for s in range(t+1)],[1.0]*(t+1)+[-1.0]*(t+1),0.0)
    add([iD+t for t in range(T)]+[iR+t for t in range(T)],[1.0]*T+[-1.0]*T,0.0); eqs.append(st[0]-1)
    for i in range(nbr):
        for t in range(T):
            b0=h[t]*A1[i]+P*B1[i]
            add([iD+t,iR+t],[-B1[i],B1[i]], L[i]-b0)
            add([iD+t,iR+t],[B1[i],-B1[i]], L[i]+b0)
    Asp=sp.csr_matrix((vals,(rows,cols)),shape=(st[0],nv)); b=np.array(rhs)
    c=np.zeros(nv)
    res=linprog(c,A_ub=Asp,b_ub=b,A_eq=Asp[eqs],b_eq=b[eqs],
                bounds=[(0,0.3*P)]*T+[(0,0.15*P)]*T,method='highs')
    if verbose: print(P, res.status, res.message)
    return res.status==0, res
for P in [374.0, 374.007, 374.01, 374.1, 372.3, 376.0]:
    ok,_=feas(P); print(P, ok)
