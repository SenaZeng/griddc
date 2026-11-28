import numpy as np, pandas as pd
co=np.load('coeffs.npz'); F_bg=co['F_bg']; F_dc=co['F_dc']; L=co['L']
b=np.load('bounds.npz'); h=b['h']
limits=pd.read_csv('limits.csv')
P=205.21309595410625
flows=h[:,None]*F_bg[None,:] + P*F_dc[None,:]
absf=np.abs(flows)
margin=(L[None,:]-absf)
print('min margin', margin.min())
idx=np.unravel_index(np.argmin(margin), margin.shape)
print('limiting hour, branch', idx[0]+1, limits.branch_id[idx[1]], 'margin', margin[idx], 'flow', flows[idx], 'limit', L[idx[1]])
# max loading ratio
print('max ratio', (absf/L[None,:]).max())
# count near limit
print('count margins <1', (margin<1).sum())
# Find P slightly above to see violations
P2=P+0.001
flows2=h[:,None]*F_bg[None,:] + P2*F_dc[None,:]
print('min margin at P+0.001', (L[None,:]-np.abs(flows2)).min())
# P min constrained by all
