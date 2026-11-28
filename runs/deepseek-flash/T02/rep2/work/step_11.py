import numpy as np, pandas as pd, json
from scipy.optimize import linprog
F0=np.load('F0.npy'); PTDF=np.load('PTDF.npy')
gens=pd.read_csv('generators.csv'); limits=pd.read_csv('limits.csv')
branch_ids=[f'line_{i}' for i in range(33)]+[f'trafo_{i}' for i in range(5)]
normal=limits.set_index('branch_id').loc[branch_ids].normal_mw.values
ng=len(gens); nx=ng+1; dc_idx=ng
A=np.zeros((len(branch_ids),nx))
for k,r in gens.reset_index(drop=True).iterrows(): A[:,k]=PTDF[:,int(r.bus)]
A[:,dc_idx]=-PTDF[:,8]
Aub=np.vstack([A,-A]); bub=np.concatenate([normal-F0, normal+F0])
Aeq=np.zeros((1,nx)); Aeq[0,:ng]=1; Aeq[0,dc_idx]=-1
total_load=2973.975
def solve(extra_dc=0.0, fixed_dc=None):
    Aeq2=Aeq.copy(); beq=[total_load+ (extra_dc)]
    lo=[(0,float(r.p_max_mw)) for _,r in gens.iterrows()]
    if fixed_dc is not None:
        Aeq2=np.vstack([Aeq2, np.eye(1,nx,dc_idx)])
        beq=beq+[fixed_dc]
    c=np.zeros(nx); c[dc_idx]=-1
    return linprog(c,A_ub=Aub,b_ub=bub,A_eq=Aeq2,b_eq=beq,bounds=lo+[(0,None)],method='highs')
r=solve()
print('opt',r.fun, r.x[dc_idx])
for d in [1e-6,1e-4,1e-3,0.01]:
    rr=solve(extra_dc=0)
    # force dc >= opt+d via bound
    rr2=linprog(np.zeros(nx),A_ub=Aub,b_ub=bub,A_eq=Aeq,b_eq=[total_load],bounds=[(0,float(g.p_max_mw)) for _,g in gens.iterrows()]+[(r.x[dc_idx]+d,None)],method='highs')
    print('force +',d, rr2.status, rr2.message[:60])
x=r.x
disp={g.gen_id: float(round(v,10)) for g,v in zip(gens.itertuples(), x[:ng])}
print('dc',x[dc_idx])
print(json.dumps(disp))
print('sum',sum(disp.values()))
# check with rounded dispatch exactly and compute flows analytically
xr=np.array([disp[g] for g in gens.gen_id]+[x[dc_idx]])
F=F0+A@xr
print('viol',np.max(np.abs(F)-normal), 'line9',F[9])
