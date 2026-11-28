import numpy as np, pandas as pd, pandapower as pp
from scipy.optimize import linprog
# Reload arrays and compute alpha/beta same way
net=pp.from_json('network.json'); gens=pd.read_csv('generators.csv'); lims=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
A=np.load('A.npy'); buses=list(net.bus.index); S=gens.p_max_mw.sum(); G=gens.groupby('bus')['p_max_mw'].sum().to_dict(); L=net.load.groupby('bus')['p_mw'].sum(); B=L.sum(); Ldict=L.to_dict()
H=np.array([G.get(b,0.0)/S*B - Ldict.get(b,0.0) for b in buses])
D=np.array([G.get(b,0.0)/S - (1.0 if b==0 else 0.0) for b in buses])
alpha=A@H; beta=A@D; h=lp['h'].values; limits=lims['normal_mw'].values; T=len(h)
# maximize P s.t. -L <= alpha h + beta P <= L; P <= S-Bh
c=[-1.0]; bounds=[(0,None)]
A_ub=[]; b_ub=[]
for l in range(len(limits)):
    for ht in h:
        # beta P <= L - a h
        A_ub.append([beta[l]]); b_ub.append(limits[l]-alpha[l]*ht)
        A_ub.append([-beta[l]]); b_ub.append(limits[l]+alpha[l]*ht)
for ht in h:
    A_ub.append([1.0]); b_ub.append(S-B*ht)
res=linprog(c, A_ub=np.array(A_ub), b_ub=np.array(b_ub), bounds=bounds, method='highs')
print('LP rigid', res.success, -res.fun)
# formula min
cands=[]
for l in range(len(limits)):
    for ht in h:
        if beta[l]>1e-12: cands.append((limits[l]-alpha[l]*ht)/beta[l])
        elif beta[l]<-1e-12: cands.append((limits[l]+alpha[l]*ht)/(-beta[l]))
for ht in h: cands.append(S-B*ht)
print('formula min', np.min(cands))
