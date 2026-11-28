import numpy as np, pandas as pd, pandapower as pp, copy
x=np.load('lpsol3.npy'); ub=np.load('ub.npy'); lb=np.load('lb.npy'); T=len(ub)
A=np.load('A.npy'); B=np.load('B.npy'); M=np.load('M.npy'); lim=pd.read_csv('limits.csv'); lims=lim.normal_mw.values
h=pd.read_csv('load_profile.csv').h.values
P=x[0];D=x[1:1+T];r=x[1+T:1+2*T];C=x[1+2*T:1+3*T];R=x[1+3*T:1+4*T]
X=P-D+r
need=np.maximum(0,P-ub)
print("P",P)
print("d-need: max",(D-need).max(),"hours with d>need+1e-9:",(D>need+1e-9).sum(),"max r",r.max(),"r>0 hours",(r>1e-9).sum())
sl=slice(1485,1520)
np.set_printoptions(precision=3,suppress=True,linewidth=250)
print("ub",ub[sl]);print("need",need[sl]);print("d",D[sl]);print("r",r[sl]);print("x",X[sl])
# linear flow check
F=A[:,None]*h[None,:]+B[:,None]*X[None,:]
viol=np.abs(F)-lims[:,None]
print("max flow violation",viol.max())
i=np.unravel_index(np.argmax(viol),viol.shape); print("at branch",lim.branch_id[i[0]],"hour",i[1],F[i],lims[i[0]])
print("top 5 tight:",sorted(zip(viol.max(axis=1),lim.branch_id),reverse=True)[:5])
