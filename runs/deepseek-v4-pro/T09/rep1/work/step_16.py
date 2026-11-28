import numpy as np, pandas as pd
from scipy.optimize import linprog
from scipy.sparse import csr_matrix
data=np.load('coeffs.npz')
alpha=np.concatenate([data['line_a'],data['trafo_a']]); beta=np.concatenate([data['line_b'],data['trafo_b']])
limits_df=pd.read_csv('limits.csv')
line_lim=limits_df[limits_df.branch_id.str.startswith('line_')].copy(); trafo_lim=limits_df[limits_df.branch_id.str.startswith('trafo_')].copy()
line_lim['idx']=line_lim.branch_id.str.split('_').str[1].astype(int); trafo_lim['idx']=trafo_lim.branch_id.str.split('_').str[1].astype(int)
line_lim=line_lim.sort_values('idx'); trafo_lim=trafo_lim.sort_values('idx')
F=np.concatenate([line_lim.normal_mw.values,trafo_lim.normal_mw.values])
h=pd.read_csv('load_profile.csv').h.values.astype(float)
T=len(h); nK=len(F)
A=[]; b=[]
for t in range(T):
    for k in range(nK):
        # bP <= F-a
        A.append([beta[k]]); b.append(F[k]-alpha[k]*h[t])
        # -bP <= F+a
        A.append([-beta[k]]); b.append(F[k]+alpha[k]*h[t])
A=np.array(A); b=np.array(b)
res=linprog([-1.0], A_ub=A, b_ub=b, bounds=[(0,None)], method='highs')
print(res.success,res.fun,res.x)
