import numpy as np, pandas as pd, scipy.sparse as sp, time
from scipy.optimize import linprog
ub=np.load('ub.npy'); lb=np.load('lb.npy'); T=len(ub)
def solve(Pfix=None, cap=True):
    iP=0; iD=1; iRV=1+T; iC=1+2*T; iRC=1+3*T; nv=1+4*T
    ur=[];uc=[];uv=[];ubv=[];nr=0; er=[];ec=[];ev=[];ebv=[];ne=0
    def addub(e,b):
        nonlocal nr
        for j,v in e: ur.append(nr);uc.append(j);uv.append(v)
        ubv.append(b); nr+=1
    def addeq(e,b):
        nonlocal ne
        for j,v in e: er.append(ne);ec.append(j);ev.append(v)
        ebv.append(b); ne+=1
    for t in range(T):
        addub([(iP,-0.3),(iD+t,1.0)],0.0)
        addub([(iP,-0.15),(iRV+t,1.0)],0.0)
        addub([(iP,1.0),(iD+t,-1.0),(iRV+t,1.0)],ub[t])
        addub([(iP,-1.0),(iD+t,1.0),(iRV+t,-1.0)],-lb[t])
    for t in range(T):
        addeq([(iC+t,1.0)]+([(iC+t-1,-1.0)] if t>0 else [])+[(iD+t,-1.0)],0.0)
        addeq([(iRC+t,1.0)]+([(iRC+t-1,-1.0)] if t>0 else [])+[(iRV+t,-1.0)],0.0)
    for t in range(T):
        if t>=6: addub([(iC+t-6,1.0),(iRC+t,-1.0)],0.0)
        addub([(iRC+t,1.0),(iC+t,-1.0)],0.0)
    if cap: addub([(iP,-0.001*T)]+[(iD+t,1.0) for t in range(T)],0.0)
    addeq([(iRC+T-1,1.0),(iC+T-1,-1.0)],0.0)
    A_ub=sp.coo_matrix((uv,(ur,uc)),shape=(nr,nv)).tocsr(); b_ub=np.array(ubv)
    A_eq=sp.coo_matrix((ev,(er,ec)),shape=(ne,nv)).tocsr(); b_eq=np.array(ebv)
    bounds=[(0,None)]*nv
    if Pfix is not None:
        bounds[iP]=(Pfix,Pfix)
    c=np.zeros(nv)
    if Pfix is None: c[iP]=-1.0
    else:
        c[iD:iD+T]=1.0   # minimize total d
    res=linprog(c,A_ub=A_ub,b_ub=b_ub,A_eq=A_eq,b_eq=b_eq,bounds=bounds,method='highs')
    return res
r=solve(None,cap=False); print("no cap: P*",-r.fun, r.status)
for Pf in [216.0, 216.016, 216.017, 216.02, 216.05]:
    r=solve(Pf); print(Pf,"status",r.status,"min sum d",r.fun if r.status==0 else None,"cap",0.001*Pf*T)
