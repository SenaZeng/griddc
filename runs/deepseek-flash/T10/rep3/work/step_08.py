import numpy as np, pandas as pd
f1=np.load('f1.npy'); f2=np.load('f2.npy')
lim=pd.read_csv('limits.csv')
normal=lim.normal_mw.values
a=f1; b=f2
Lsum=3014.16; GT=3405.0
h=pd.read_csv('load_profile.csv').h.values
T=len(h)
print(T, h.min(), h.max())
# interval per hour
lo=-np.inf*np.ones(T); hi=np.inf*np.ones(T)
which_lo=[None]*T; which_hi=[None]*T
for k in range(len(a)):
    if abs(b[k])<1e-12:
        viol = np.abs(a[k]*h)>normal[k]
        if viol.any(): print('static violation branch',k,viol.sum())
        continue
    t1=(-normal[k]-a[k]*h)/b[k]
    t2=( normal[k]-a[k]*h)/b[k]
    l=np.minimum(t1,t2); u=np.maximum(t1,t2)
    upd=l>lo; lo[upd]=l[upd]; which_lo=np.where(upd,k,which_lo) if isinstance(which_lo,np.ndarray) else which_lo
    upd2=u<hi; hi[upd2]=u[upd2]
# gen capacity
hi=np.minimum(hi, GT-h*Lsum)
lo=np.maximum(lo, 0.0)
print('lo max', lo.max(), 'hi min', hi.min())
print('count lo>0', (lo>0).sum())
rigid=hi.min()
print('rigid Pmax', rigid, 'at h', h[np.argmin(hi)])
print('feasible interval check', (lo<=hi).all(), (lo>hi).sum())
np.save('lo.npy',lo); np.save('hi.npy',hi)
np.save('h_arr.npy',h)