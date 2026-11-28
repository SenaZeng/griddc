import numpy as np
sol=np.load('lp_solution.npz'); d=sol['d']; r=sol['r']; x=sol['x']; P=float(sol['P'][0])
print('nonzero d', (d>1e-7).sum(), 'nonzero r', (r>1e-7).sum())
idx=np.where((d>1e-7)|(r>1e-7))[0]
print('first/last active', idx[:10], idx[-10:])
print('both positive count', ((d>1e-7)&(r>1e-7)).sum())
print('d>r count', (d>r+1e-9).sum(), 'r>d count', (r>d+1e-9).sum())
print('max d', d.max(), 'at', np.argmax(d)+1, 'max r', r.max(), 'at', np.argmax(r)+1)
print('hours with d positive', (d>1e-7).sum())
print('sum d positive', d[d>1e-7].sum())
