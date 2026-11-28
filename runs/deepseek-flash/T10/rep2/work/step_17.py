import numpy as np, pandas as pd
b=np.load('bounds.npz'); Gup=b['Gup']; Glo=b['Glo']; T=len(Gup); h=b['h']
x=np.load('lp_res.npy')
P=x[0]; d=x[1:T+1]; z=x[T+1:2*T+1]
r = d - z + np.concatenate([[0.0], z[:-1]])
print('P',P)
print('check r>=0',r.min(),'r<=0.15P',(r-0.15*P).max(),'d in [0,0.3P]',d.min(),(d-0.3*P).max())
C=np.cumsum(d); R=np.cumsum(r)
print('z consistency', np.abs((C-R)-z).max(), 'z>=0',z.min(),'z_T',z[-1], 'C-R end',(C-R)[-1])
# R(t) >= C(t-6)
Cshift=np.concatenate([np.zeros(6), C[:-6]])
print('R>=C(t-6):',(R-Cshift).min() if T>6 else 0)
print('sum d',d.sum(),'<= 0.001 P T',0.001*P*T)
print('x <= Gup-P max viol',(z-np.concatenate([[0],z[:-1]]) +P-Gup).max())
# inspect window
for t in range(8435,8480):
    print(t, round(h[t-1],4), round(Gup[t-1],2), round(d[t-1],3), round(r[t-1],3), round(z[t-1],3), round(P-Gup[t-1],2))
