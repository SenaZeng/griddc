import numpy as np
b=np.load('bounds2.npz'); Gup=b['Gup']; h=b['h']; T=len(Gup)
x=np.load('lp_res2.npy'); P=x[0]; d=x[1:T+1]; z=x[T+1:2*T+1]
r=d-z+np.concatenate([[0.0],z[:-1]])
exc = d - np.maximum(0,P-Gup)
print('P',P,'sum exc',exc.sum(), 'max exc', exc.max())
idx=np.where(exc>1e-6)[0]
print('num hours with extra d', idx.size)
print(idx[:40]+1)
for t in idx[:8]:
    print('---', t+1)
    for k in range(t-4,t+6):
        if 0<=k<T:
            print(k+1, round(h[k],4), round(Gup[k],3), 'd=%.3f r=%.3f z=%.3f'%(d[k],r[k],z[k]))
