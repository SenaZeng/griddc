import numpy as np
h=np.load('h_arr.npy'); hi=np.load('hi.npy'); lo=np.load('lo.npy')
T=len(h)
print('hi min/max', hi.min(), hi.max())
print('quantiles of hi', np.percentile(hi,[0,1,5,10,25,50,75,90,100]))
# which branch binds at min h
for P in [205.3, 210, 220, 250, 300]:
    need = np.maximum(0, P-hi)
    print(P, 'sum need', need.sum(), 'limit', 0.001*P*T, 'nhours', (need>1e-12).sum(), 'maxneed', need.max(), 'dmax', 0.3*P)
# look at low-h hours pattern
idx = np.argsort(hi)[:40]
print(sorted(idx))
print(h[idx])