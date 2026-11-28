src = r'''
import numpy as np, pandas as pd, pickle, json
from scipy.optimize import linprog
dd=pickle.load(open('coef.pkl','rb')); res=dd['res']; Lsum=dd['Lsum']; P=dd['P']
lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
bids=list(lim.branch_id); nb=len(bids); norm=lim.normal_mw.values; emer=lim.emergency_mw.values
T=168; D=6; phi=0.3; rho=0.15
rows=[]
for j in range(nb): rows.append((res['base']['c0'][j],res['base']['cL'][j],res['base']['cx'][j],norm[j]))
for k,name in enumerate(bids):
    if name not in res: continue
    for j in range(nb):
        if j==k: continue
        rows.append((res[name]['c0'][j],res[name]['cL'][j],res[name]['cx'][j],emer[j]))
def bounds(MARG):
    lo=np.full(T,-1e9); hi=np.full(T,1e9)
    for t in range(T):
        L=lp.h.values[t]*Lsum
        for (c0,cL,cx,lm) in rows:
            a=c0+cL*L; b=cx; lm2=lm-MARG
            if abs(b)<1e-12: assert abs(a)<=lm2+1e-9
            else:
                x1=(-lm2-a)/b; x2=(lm2-a)/b
                lo[t]=max(lo[t],min(x1,x2)); hi[t]=min(hi[t],max(x1,x2))
    return lo,hi
def lp_solve(lo,hi):
    c=np.zeros(2*T); c[:T]=1.0
    A=[];bb=[]
    for t in range(T):
        row=np.zeros(2*T); row[t]=-1; row[T+t]=1; A.append(row); bb.append(hi[t]-P)
        row=np.zeros(2*T); row[t]=1; row[T+t]=-1; A.append(row); bb.append(P-lo[t])
        row=np.zeros(2*T); row[T:T+t+1]=1; row[0:t+1]-=1; A.append(row); bb.append(0.0)
        if t-D>=0:
            row=np.zeros(2*T); row[0:t-D+1]=1; row[T:T+t+1]=-1; A.append(row); bb.append(0.0)
    Aeq=np.zeros((1,2*T)); Aeq[0,:T]=1; Aeq[0,T:]=-1
    return linprog(c,A_ub=np.array(A),b_ub=np.array(bb),A_eq=Aeq,b_eq=[0],bounds=[(0,phi*P)]*T+[(0,rho*P)]*T,method='highs',
                   options=dict(primal_feasibility_tolerance=1e-10,dual_feasibility_tolerance=1e-10))
for MARG in [1e-4, 1e-5]:
    lo,hi=bounds(MARG); s=lp_solve(lo,hi); print('MARG',MARG,'status',s.status,'obj',s.fun)
    if MARG==1e-4:
        d=np.maximum(s.x[:T],0); r=np.maximum(s.x[T:],0)
        r[-1]+= np.cumsum(d)[-1]-np.cumsum(r)[-1]
        C=np.cumsum(d); R=np.cumsum(r); xx=P-d+r
        print(' winA',min(R[t]-(C[t-6] if t-6>=0 else 0) for t in range(T)),'winB',np.min(C-R),'x-hi',np.max(xx-hi),'r ok',r.max()<=rho*P,'d ok',d.max()<=phi*P)
        worst=0;info=None
        for t in range(T):
            L=lp.h.values[t]*Lsum
            f=res['base']['c0']+res['base']['cL']*L+res['base']['cx']*xx[t]
            u=np.max(np.abs(f)/norm)
            if u>worst: worst=u;info=(t+1,'base',bids[int(np.argmax(np.abs(f)/norm))],np.max(np.abs(f)-norm))
            for k,name in enumerate(bids):
                if name not in res: continue
                f2=res[name]['c0']+res[name]['cL']*L+res[name]['cx']*xx[t]
                mask=np.ones(nb,bool); mask[k]=False
                u2=np.max(np.abs(f2[mask])/emer[mask])
                if u2>worst: worst=u2;info=(t+1,name,bids[int(np.argmax(np.where(mask,np.abs(f2)/emer,0)))],np.max(np.abs(f2[mask])-emer[mask]))
        print(' worst',worst,info)
        np.save('d_c.npy',d); np.save('r_c.npy',r)
'''
open('fin4.py','w').write(src); exec(compile(src,'fin4.py','exec'))
