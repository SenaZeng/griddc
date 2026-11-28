import numpy as np, pandas as pd
x=np.load('lpsol.npy'); ub=np.load('ub.npy'); lb=np.load('lb.npy'); T=len(ub)
P=x[0]; D=x[1:1+T]; R=x[1+T:1+2*T]; C=x[1+2*T:1+3*T]; RN=x[1+3*T:1+4*T]
print("P",P)
print("max d-0.3P",(D-0.3*P).max(),"max r-0.15P",(RN-0.15*P).max())
print("max x-ub",(P-D+RN-ub).max(),"min x-lb",(P-D+RN-lb).min())
dr=np.concatenate([[0],np.diff(C)])-D
print("cum check",np.abs(dr).max(), np.abs(np.concatenate([[0],np.diff(R)])-RN).max())
print("max C(t-6)-R(t)", max((C[t-6]-R[t]) for t in range(6,T)))
print("max R-C",(R-C).max(), "end diff", R[-1]-C[-1])
print("sum d",D.sum(),"cap",0.001*T*P)
print("sum r",RN.sum())
# look at region 1480-1510
np.set_printoptions(precision=3,suppress=True,linewidth=250)
sl=slice(1485,1520)
print("ub",ub[sl]); print("need",np.maximum(0,P-ub[sl]))
print("d ",D[sl]); print("r ",RN[sl]); print("cap",np.minimum(0.15*P,ub[sl]-P))
print("C-R",(C-R)[sl])
