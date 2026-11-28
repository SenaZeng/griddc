import numpy as np
b=np.load('bounds.npz'); ub=b['ub']; h=b['h']; sol=np.load('lp_solution.npz'); P=float(sol['P'][0]); d=sol['d']; r=sol['r']
deficit=np.maximum(0, P-ub)
print('sum deficit P-ub where ub<P', deficit.sum())
print('hours ub<P', (ub<P).sum(), 'max deficit', deficit.max())
print('sum d', d.sum(), 'cap', 0.001*P*len(ub))
# spare for r: ub-P positive sum
spare=np.maximum(0, ub-P)
print('sum spare ub-P', spare.sum(), 'hours', (ub>P).sum())
# Is sum deficit maybe same as sum d?
print('ratio', deficit.sum()/d.sum())
