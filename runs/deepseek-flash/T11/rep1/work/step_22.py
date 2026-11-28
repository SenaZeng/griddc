src = r'''
import numpy as np, pandas as pd, pickle, json
from scipy.optimize import linprog
dd=pickle.load(open('coef.pkl','rb')); res=dd['res']; Lsum=dd['Lsum']; P=dd['P']
lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
bids=list(lim.branch_id); nb=len(bids); norm=lim.normal_mw.values; emer=lim.emergency_mw.values
lo=np.load('lo_m.npy'); hi=np.load('hi_m.npy'); T=168; D=6; phi=0.3; rho=0.15
c=np.zeros(2*T); c[:T]=1.0
A=[];bb=[]
for t in range(T):
    row=np.zeros(2*T); row[t]=-1; row[T+t]=1; A.append(row); bb.append(hi[t]-P)
    row=np.zeros(2*T); row[t]=1; row[T+t]=-1; A.append(row); bb.append(P-lo[t])
    row=np.zeros(2*T); row[T:T+t+1]=1; row[0:t+1]-=1; A.append(row); bb.append(0.0)
    if t-D>=0:
        row=np.zeros(2*T); row[0:t-D+1]=1; row[T:T+t+1]=-1; A.append(row); bb.append(0.0)
Aeq=np.zeros((1,2*T)); Aeq[0,:T]=1; Aeq[0,T:]=-1
sol=linprog(c,A_ub=np.array(A),b_ub=np.array(bb),A_eq=Aeq,b_eq=[0],bounds=[(0,phi*P)]*T+[(0,rho*P)]*T,method='highs')

d=np.round(sol.x[:T],9); r=np.round(sol.x[T:],9)
delta=np.cumsum(d)[-1]-np.cumsum(r)[-1]
print('delta',delta)
r[-1]=np.round(r[-1]+delta,9)
print('sum d',d.sum(),'sum r',r.sum())
C=np.cumsum(d); R=np.cumsum(r); x=P-d+r
print('min R-C(t-6):', min([R[t]-(C[t-6] if t-6>=0 else 0) for t in range(T)]))
print('min C-R:', np.min(C-R))
print('d bounds', d.min(), d.max(), 0.3*P, ' r bounds', r.min(), r.max(), 0.15*P)
print('max x-hi', np.max(x-hi), 'min lo-x', np.min(lo-x), 'min x', x.min())
# full check vs TRUE limits
worst=0; info=None; viol=0
for t in range(T):
    L=lp.h.values[t]*Lsum
    f=res['base']['c0']+res['base']['cL']*L+res['base']['cx']*x[t]
    u=np.max(np.abs(f)/norm); 
    if u>worst: worst=u; info=(t+1,'base',bids[int(np.argmax(np.abs(f)/norm))])
    for k,name in enumerate(bids):
        if name not in res: continue
        f2=res[name]['c0']+res[name]['cL']*L+res[name]['cx']*x[t]
        mask=np.ones(nb,bool); mask[k]=False
        u2=np.max(np.abs(f2[mask])/emer[mask])
        if u2>worst: worst=u2; info=(t+1,name,bids[int(np.argmax(np.where(mask,np.abs(f2)/emer,0)))])
    # absolute margin
    m1=np.max(np.abs(f)-norm); 
    for k,name in enumerate(bids):
        if name not in res: continue
        f2=res[name]['c0']+res[name]['cL']*L+res[name]['cx']*x[t]
        mask=np.ones(nb,bool); mask[k]=False
        m2=np.max(np.abs(f2[mask])-emer[mask])
        if m2>0: viol+=1
    if m1>0: viol+=1
print('worst ratio', worst, info, 'violations>0:', viol)
json.dump({'d':d.tolist(),'r':r.tolist()}, open('answer.json','w'))
print('saved')
'''
open('fin.py','w').write(src); exec(compile(src,'fin.py','exec'))
