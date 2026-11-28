import numpy as np, pandas as pd
x=np.load('flex_x.npy')
T=168; P=x[0]; d=x[1:1+T]; r=x[1+T:1+2*T]
data=np.load('lp_data.npz'); A=data['A']; B=data['B']; lim=data['lim']; h=data['h']
margins=[]; 
for t in range(T):
    xdc=P-d[t]+r[t]
    flows=h[t]*A+B*xdc
    for j in range(len(lim)):
        margins.append((abs(flows[j])-lim[j], t,j,flows[j],lim[j],h[t],xdc,d[t],r[t]))
margins.sort(reverse=True)
print('top margins')
for m in margins[:10]: print(m)
# also backlog slack top
C=np.cumsum(d); R=np.cumsum(r)
print('R-C min?', np.max(R-C))
back=[]
for k in range(6,T):
    back.append((np.concatenate([np.zeros(6), C[:-6]])[k] - R[k], k))
back.sort(reverse=True)
print('C(t-6)-R top', back[:5])
print('d>0 indices', np.where(d>1e-7)[0])
print('r>0 indices', np.where(r>1e-7)[0])
