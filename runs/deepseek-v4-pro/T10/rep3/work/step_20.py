import numpy as np
d=np.load('interval_bounds.npz')
LB=d['LB']; UB=d['UB']; T=int(d['T']); h=d['h']
P=216.01609065738927
req=np.sum(np.maximum(0, P-UB))
print('required def', req, 'budget',0.001*P*T)
print('diff', req - 0.001*P*T)
# count hours UB < P
print('count UB<P', np.sum(UB<P))
# max shortfall
print('max shortfall', np.max(P-UB))
# UB min
print('UB min', UB.min())
