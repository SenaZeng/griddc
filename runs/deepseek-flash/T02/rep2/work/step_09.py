import numpy as np, pandas as pd
from scipy.optimize import linprog
F0=np.load('F0.npy'); PTDF=np.load('PTDF.npy')
gens=pd.read_csv('generators.csv'); limits=pd.read_csv('limits.csv')
branch_ids=[f'line_{i}' for i in range(33)]+[f'trafo_{i}' for i in range(5)]
lim=limits.set_index('branch_id').loc[branch_ids]
normal=lim.normal_mw.values
ng=len(gens); nx=ng+1; dc_idx=ng
A=np.zeros((len(branch_ids),nx))
for k,r in gens.reset_index(drop=True).iterrows():
    A[:,k]=PTDF[:,int(r.bus)]
A[:,dc_idx]=-PTDF[:,8]
# constraints: F0 + A x <= normal ; -(F0+Ax) <= normal
Aub=np.vstack([A,-A]); bub=np.concatenate([normal-F0, normal+F0])
# equality sum p - dc = total_load
Aeq=np.zeros((1,nx)); Aeq[0,:ng]=1; Aeq[0,dc_idx]=-1
total_load=2973.975
beq=[total_load]
c=np.zeros(nx); c[dc_idx]=-1
bounds=[(0,float(r.p_max_mw)) for _,r in gens.iterrows()]+[(0,None)]
res=linprog(c,A_ub=Aub,b_ub=bub,A_eq=Aeq,b_eq=beq,bounds=bounds,method='highs')
print(res.status,res.message,res.fun)
x=res.x
print('dc=',x[dc_idx])
disp={r.gen_id:float(x[k]) for k,r in gens.reset_index(drop=True).iterrows()}
print(disp)
print('sum gen',sum(disp.values()),'load+dc',total_load+x[dc_idx])
F=F0+A@x
df=pd.DataFrame({'branch':branch_ids,'flow':F,'limit':normal,'slack':normal-np.abs(F)})
print(df.to_string())
print('max viol', np.max(np.abs(F)-normal))
