import numpy as np, json
dat=np.load('bounds.npz'); xlo=dat['xlo']; xhi=dat['xhi']
pl=np.load('plan.npz'); d=pl['d']; r=pl['r']
P=158.4; T=168; D=6
C=np.cumsum(d); R=np.cumsum(r)
print('min d', d.min(), 'max d', d.max(), 'min r', r.min(), 'max r', r.max())
print('window upper slack min:', np.min(C-R))
low = np.array([C[t-D] if t>=D else 0 for t in range(T)])
print('window lower slack min:', np.min(R-low))
print('end balance:', R[-1]-C[-1])
x=P-d+r
print('x within [xlo,xhi]:', np.min(x-xlo), np.min(xhi-x))
print('binding xhi hours:', np.where(xhi-x<1e-6)[0]+1)