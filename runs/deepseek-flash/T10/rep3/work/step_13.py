import numpy as np, scipy.sparse as sp, time
from scipy.optimize import linprog
h=np.load('h_arr.npy'); hi=np.load('hi.npy'); lo=np.load('lo.npy'); T=len(h)
# alt formulation: vars d(T), r(T), C(T), R(T), P
iD=0; iR=T; iC=2*T; iRR=3*T; iP=4*T; nv=4*T+1
Aeq_r=[];Aeq_c=[];Aeq_v=[];beq=[]
for t in range(T):
    # C(t)-C(t-1)-d(t)=0
    Aeq_r+= [t,t,t] if t>0 else [t,t]
    Aeq_c+= [iC+t, iD+t] + ([iC+t-1] if t>0 else [])
    Aeq_v+= [1.0,-1.0] + ([-1.0] if t>0 else [])
    beq.append(0.0)
for t in range(T):
    row=T+t
    Aeq_r+= [row,row,row] if t>0 else [row,row]
    Aeq_c+= [iRR+t, iR+t] + ([iRR+t-1] if t>0 else [])
    Aeq_v+= [1.0,-1.0] + ([-1.0] if t>0 else [])
    beq.append(0.0)
A_eq=sp.coo_matrix((Aeq_v,(Aeq_r,Aeq_c)),shape=(2*T,nv)).tocsr()
u_r=[];u_c=[];u_v=[];bub=[];row=0
for t in range(T):  # P-d+r<=hi
    u_r+=[row]*3;u_c+=[iP,iD+t,iR+t];u_v+=[1,-1,1];bub.append(hi[t]);row+=1
for t in range(T):  # d-r-P<=-lo
    u_r+=[row]*3;u_c+=[iD+t,iR+t,iP];u_v+=[1,-1,-1];bub.append(-lo[t]);row+=1
for t in range(T):  # R(t)-C(t)<=0
    u_r+=[row,row];u_c+=[iRR+t,iC+t];u_v+=[1,-1];bub.append(0.0);row+=1
for t in range(6,T): # C(t-6)-R(t)<=0
    u_r+=[row,row];u_c+=[iC+t-6,iRR+t];u_v+=[1,-1];bub.append(0.0);row+=1
for t in range(T): # d-0.3P<=0
    u_r+=[row,row];u_c+=[iD+t,iP];u_v+=[1,-0.3];bub.append(0.0);row+=1
for t in range(T): # r-0.15P<=0
    u_r+=[row,row];u_c+=[iR+t,iP];u_v+=[1,-0.15];bub.append(0.0);row+=1
for t in range(T): # sum d - eps*T*P <= 0
    u_r.append(row);u_c.append(iD+t);u_v.append(1.0)
u_r.append(row);u_c.append(iP);u_v.append(-0.001*T);bub.append(0.0);row+=1
u_r.append(row);u_c.append(iRR+T-1);u_v.append(1.0)  # R(T)<=0 forces R(T)=0 (since >=0)
bub.append(0.0);row+=1
u_r.append(row);u_c.append(iC+T-1);u_v.append(-1.0)  # -C(T)<=0 -> C(T)>=0 trivial
bub.append(0.0);row+=1
A_ub=sp.coo_matrix((u_v,(u_r,u_c)),shape=(row,nv)).tocsr()
c=np.zeros(nv);c[iP]=-1
bounds=[(0,None)]*(4*T)+[(0,None)]
t0=time.time()
res=linprog(c,A_ub=A_ub,b_ub=np.array(bub),A_eq=A_eq,b_eq=np.array(beq),bounds=bounds,method='highs')
print(time.time()-t0,res.status,res.message,'P=',-res.fun)
z=res.x
print('sumd',z[:T].sum(),'sumR',z[T:2*T].sum(),'C(T)',z[iC+T-1],'R(T)',z[iRR+T-1])