import numpy as np, pandas as pd
data=np.load('coeffs.npz')
alpha=np.concatenate([data['line_a'],data['trafo_a']]); beta=np.concatenate([data['line_b'],data['trafo_b']])
limits_df=pd.read_csv('limits.csv')
line_lim=limits_df[limits_df.branch_id.str.startswith('line_')].copy(); trafo_lim=limits_df[limits_df.branch_id.str.startswith('trafo_')].copy()
line_lim['idx']=line_lim.branch_id.str.split('_').str[1].astype(int); trafo_lim['idx']=trafo_lim.branch_id.str.split('_').str[1].astype(int)
line_lim=line_lim.sort_values('idx'); trafo_lim=trafo_lim.sort_values('idx')
F=np.concatenate([line_lim.normal_mw.values,trafo_lim.normal_mw.values])
h=pd.read_csv('load_profile.csv').h.values.astype(float); T=len(h)
lp=np.load('lp_result.npz'); P=float(lp['P']); d=lp['d']; r=lp['r']
print('P',P)
for k in range(len(F)):
    arr=np.array([abs(alpha[k]*h[t]+beta[k]*(P-d[t]+r[t]))-F[k] for t in range(T)])
    if arr.max()>-1e-5:
        t=arr.argmax(); print('binding k',k,'F',F[k],'t',t,'h',h[t],'flow',alpha[k]*h[t]+beta[k]*(P-d[t]+r[t]),'x',P-d[t]+r[t],'d,r',d[t],r[t])
# Show d/r non-zero hours
nz=np.where((d>1e-8)|(r>1e-8))[0]
print('num nz',len(nz))
print(list(zip(nz,h[nz],d[nz],r[nz],P-d[nz]+r[nz])))
