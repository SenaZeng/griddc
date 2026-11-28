import numpy as np, scipy.sparse as sp
from scipy.optimize import linprog
b=np.load('bounds2.npz'); Gup=b['Gup']; Glo=b['Glo']; T=len(Gup)
def feas(P):
    n=2*T
    def di(t): return t-1
    def zi(t): return T+t-1
    rows=[];cols=[];vals=[];rhs=[]
    r=0
    def add(coefs, ub):
        nonlocal r
        for cc,v in coefs: rows.append(r); cols.append(cc); vals.append(v)
        rhs.append(ub); r+=1
    for t in range(1,T+1):
        c=[(zi(t),-1.0)]+([(zi(t-1),1.0)] if t>1 else [])
        add(c, Gup[t-1]-P)
        c=[(zi(t),1.0)]+([(zi(t-1),-1.0)] if t>1 else [])
        add(c, -Glo[t-1]+P)
        c=[(di(t),1.0),(zi(t),-1.0)]+([(zi(t-1),1.0)] if t>1 else [])
        add(c, 0.15*P)
        c=[(di(t),-1.0),(zi(t),1.0)]+([(zi(t-1),-1.0)] if t>1 else [])
        add(c, 0.0)
        add([(di(t),1.0)],0.3*P)
        add([(zi(t),1.0)]+[(di(s),-1.0) for s in range(max(1,t-5),t+1)],0.0)
    add([(di(t),1.0) for t in range(1,T+1)],0.001*T*P)
    A=sp.coo_matrix((vals,(rows,cols)),shape=(r,n)).tocsr()
    bnds=[(0,None)]*T+[(0,None)]*T
    bnds[zi(T)]=(0,0)
    res=linprog(np.zeros(n), A_ub=A, b_ub=np.array(rhs), bounds=bnds, method='highs')
    return res.status
for P in [216.0,216.016090,216.05,216.2,217.0]:
    print(P, feas(P))
