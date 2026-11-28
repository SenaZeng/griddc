import numpy as np, json, scipy.sparse as sp
from scipy.optimize import linprog

a=np.load('a.npy'); b=np.load('b.npy'); F=np.load('F.npy'); h=np.load('h.npy')
T=len(h)
A = np.outer(h,a)
# recompute rigid & ub
P_rigid=np.inf; P_ub=np.inf
for l in range(len(F)):
    if abs(b[l])<1e-12: continue
    if b[l]>0:
        P_rigid=min(P_rigid,((F[l]-A[:,l])/b[l]).min())
        P_ub=min(P_ub,((F[l]-A[:,l])/(0.7*b[l])).min())
    else:
        P_rigid=min(P_rigid,((F[l]+A[:,l])/(-b[l])).min())
        P_ub=min(P_ub,((F[l]+A[:,l])/(0.7*(-b[l]))).min())
keep=[]
for l in range(len(F)):
    e1=np.abs(A[:,l]+0.7*b[l]*P_rigid); e2=np.abs(A[:,l]+1.15*b[l]*P_ub)
    for t in np.where(np.maximum(e1,e2)>F[l]-1e-9)[0]: keep.append((l,int(t)))
print('rigid',P_rigid,'ub',P_ub,'keep',len(keep))
for l in [9,10,11]:
    print(l, 'a=',a[l],'b=',b[l],'F=',F[l])

nv = 1+3*T
iP=0
id_=lambda t:1+t
ir=lambda t:1+T+t
iB=lambda t:1+2*T+t

rows=[];cols=[];vals=[];rhs=[];sense=[]
def add(entries, rhs_, eq=False):
    r=len(rhs)
    for c,v in entries:
        rows.append(r);cols.append(c);vals.append(v)
    rhs.append(rhs_); sense.append(0 if eq else 1)

# flow constraints
for l,t in keep:
    add([(iP,b[l]),(id_(t),-b[l]),(ir(t),b[l])], F[l]-A[t,l])
    add([(iP,-b[l]),(id_(t),b[l]),(ir(t),-b[l])], F[l]+A[t,l])
# d,r caps
for t in range(T):
    add([(id_(t),1.0),(iP,-0.3)],0.0)
    add([(ir(t),1.0),(iP,-0.15)],0.0)
# backlog dynamics
for t in range(T):
    e=[(iB(t),1.0),(id_(t),-1.0),(ir(t),1.0)]
    if t>0: e.append((iB(t-1),-1.0))
    add(e,0.0,eq=True)
# window constraint B_t <= sum d_{t-5..t}
for t in range(T):
    e=[(iB(t),1.0)]+[(id_(s),-1.0) for s in range(max(0,t-5),t+1)]
    add(e,0.0)
# energy
add([(id_(t),1.0) for t in range(T)]+[(iP,-0.001*T)],0.0)

M=len(rhs)
Aub=sp.coo_matrix((vals,(rows,cols)),shape=(M,nv)).tocsr()
rhs=np.array(rhs); sense=np.array(sense)
eq=sense==0
A_eq=Aub[eq]; b_eq=rhs[eq]; A_ub=Aub[~eq]; b_ub=rhs[~eq]
bounds=[(P_rigid,P_ub)]+[(0,None)]*(2*T)+[(0,None)]*T
bounds[iB(T-1)]=(0,0)
c=np.zeros(nv); c[0]=-1
res=linprog(c,A_ub=A_ub,b_ub=b_ub,A_eq=A_eq,b_eq=b_eq,bounds=bounds,method='highs')
print(res.status,res.message)
P=res.x[0]
print('flexible P =',P)
d=res.x[1:1+T]; r=res.x[1+T:1+2*T]; B=res.x[1+2*T:]
np.savez('sol.npz',P=P,d=d,r=r,B=B,P_rigid=P_rigid,P_ub=P_ub)
print('sum d=',d.sum(),'cap=',0.001*P*T)
print('max d/P',d.max()/P,'max r/P',r.max()/P)
x=P-d+r
print('x range',x.min(),x.max())
flows=A+np.outer(x,b)
viol=np.max(np.abs(flows)-F)
print('max flow violation:',viol)
print('B(T)=',B[-1])
C=np.cumsum(d);R=np.cumsum(r)
print('R<=C viol:',np.max(R-C))
C6=np.concatenate([np.zeros(6),C[:-6]])
print('R>=C6 viol:',np.max(C6-R))