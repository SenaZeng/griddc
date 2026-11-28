import numpy as np, pandas as pd, scipy.sparse as sp
from scipy.optimize import linprog
ub=np.load('ub.npy'); lb=np.load('lb.npy'); T=len(ub)
iP=0; iD=1; iRV=1+T; iC=1+2*T; iRC=1+3*T; nv=1+4*T
ur=[];uc=[];uv=[];ubv=[];nr=0; er=[];ec=[];ev=[];ebv=[];ne=0
def addub(e,b):
    global nr
    for j,v in e: ur.append(nr);uc.append(j);uv.append(v)
    ubv.append(b); nr+=1
def addeq(e,b):
    global ne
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
addub([(iP,-0.001*T)]+[(iD+t,1.0) for t in range(T)],0.0)
addeq([(iRC+T-1,1.0),(iC+T-1,-1.0)],0.0)
A_ub=sp.coo_matrix((uv,(ur,uc)),shape=(nr,nv)).tocsr(); b_ub=np.array(ubv)
A_eq=sp.coo_matrix((ev,(er,ec)),shape=(ne,nv)).tocsr(); b_eq=np.array(ebv)
c=np.zeros(nv); c[iD:iD+T]=1.0
def feas(P):
    bounds=[(0,None)]*nv; bounds[iP]=(P,P)
    r=linprog(c,A_ub=A_ub,b_ub=b_ub,A_eq=A_eq,b_eq=b_eq,bounds=bounds,method='highs')
    return r.status==0, (r.fun if r.status==0 else None)
lo,hi=216.016,216.017
for _ in range(18):
    mid=(lo+hi)/2
    ok,_=feas(mid)
    if ok: lo=mid
    else: hi=mid
print("bisect lo,hi",repr(lo),repr(hi))
ok,sd=feas(lo); print("min sum d at lo",sd,"cap",0.001*lo*T)
print("rigid",repr(float(ub.min())))
