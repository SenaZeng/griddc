import numpy as np
x=np.load('res_x.npy'); T=8736
hi=np.load('hi.npy'); lo=np.load('lo.npy'); h=np.load('h_arr.npy')
d=x[:T]; r=x[T:2*T]; e=x[2*T:3*T]; P=x[-1]
print('P',P,'sumd',d.sum(),'sumr',r.sum(),'limit',0.001*T*P)
print('max d',d.max(),'0.3P',0.3*P,'max r',r.max(),'0.15P',0.15*P)
xx=P-d+r
print('viol lower',(lo-xx).max(),'viol upper',(xx-hi).max())
print('e min',e.min(),'e end',e[-1])
C=np.cumsum(d);R=np.cumsum(r)
for t in range(T):
    loC = C[t-6] if t>=6 else 0.0
    if R[t] > C[t]+1e-7 or R[t] < loC-1e-7: print('viol cum at',t, R[t], C[t], loC)
print('cum ok')
print('num hours with d>0',(d>1e-9).sum(),' r>0',(r>1e-9).sum())
# binding analysis
print('hours where x==hi (tight)',(np.abs(xx-hi)<1e-6).sum(),' x==lo',(np.abs(xx-lo)<1e-6).sum())
# check energy constraint tight?
print('sumd vs 0.001*T*P', d.sum(), 0.001*T*P)