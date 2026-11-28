import numpy as np, pandas as pd, scipy.sparse as sp, time
from scipy.optimize import linprog
ub=np.load('ub.npy'); lb=np.load('lb.npy'); T=len(ub)
iP=0; iD=1; iRV=1+T; iC=1+2*T; iRC=1+3*T; nv=1+4*T
ur=[];uc=[];uv=[];ubv=[];nr=0
er=[];ec=[];ev=[];ebv=[];ne=0
def addub(entries,b):
    global nr
    for j,v in entries: ur.append(nr);uc.append(j);uv.append(v)
    ubv.append(b); nr+=1
def addeq(entries,b):
    global ne
    for j,v in entries: er.append(ne);ec.append(j);ev.append(v)
    ebv.append(b); ne+=1
for t in range(T):
    addub([(iP,-0.3),(iD+t,1.0)],0.0)                      # d_t <= 0.3P
    addub([(iP,-0.15),(iRV+t,1.0)],0.0)                    # r_t <= 0.15P
    addub([(iP,1.0),(iD+t,-1.0),(iRV+t,1.0)],ub[t])        # P-d+r <= ub
    addub([(iP,-1.0),(iD+t,1.0),(iRV+t,-1.0)],-lb[t])      # P-d+r >= lb
for t in range(T):
    addeq([(iC+t,1.0)]+([(iC+t-1,-1.0)] if t>0 else [])+[(iD+t,-1.0)],0.0)   # C_t=C_{t-1}+d_t
    addeq([(iRC+t,1.0)]+([(iRC+t-1,-1.0)] if t>0 else [])+[(iRV+t,-1.0)],0.0) # R_t=R_{t-1}+r_t
for t in range(T):
    if t>=6: addub([(iC+t-6,1.0),(iRC+t,-1.0)],0.0)        # C_{t-6} <= R_t
    addub([(iRC+t,1.0),(iC+t,-1.0)],0.0)                   # R_t <= C_t
addub([(iP,-0.001*T)]+[(iD+t,1.0) for t in range(T)],0.0)
addeq([(iRC+T-1,1.0),(iC+T-1,-1.0)],0.0)
A_ub=sp.coo_matrix((uv,(ur,uc)),shape=(nr,nv)).tocsr(); b_ub=np.array(ubv)
A_eq=sp.coo_matrix((ev,(er,ec)),shape=(ne,nv)).tocsr(); b_eq=np.array(ebv)
c=np.zeros(nv); c[iP]=-1.0
t0=time.time()
res=linprog(c,A_ub=A_ub,b_ub=b_ub,A_eq=A_eq,b_eq=b_eq,bounds=[(0,None)]*nv,method='highs')
print(time.time()-t0,res.status,res.message)
print("P*",-res.fun if res.status==0 else None)
if res.status==0:
    x=res.x; np.save('lpsol3.npy',x)
    P=x[0];D=x[1:1+T];r=x[1+T:1+2*T];C=x[1+2*T:1+3*T];R=x[1+3*T:1+4*T]
    print("sum d",D.sum(),"sum r",r.sum(),"cap",0.001*T*P)
    print("cumC err",np.abs(C-np.cumsum(D)).max(),"cumR err",np.abs(R-np.cumsum(r)).max())
    print("max C(t-6)-R(t)",max(C[t-6]-R[t] for t in range(6,T)),"max R-C",(R-C).max())
    print("max x-ub",(P-D+r-ub).max(),"max d-0.3P",(D-0.3*P).max(),"max r-0.15P",(r-0.15*P).max(),"min x-lb",(P-D+r-lb).min())
