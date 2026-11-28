import numpy as np, pandas as pd, pandapower as pp
from scipy.optimize import linprog
A=np.load('A.npy'); gens=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv')
net=pp.from_json('network.json')
loads=net.load.groupby('bus').p_mw.sum().reindex(range(24),fill_value=0.0).values
tot=loads.sum(); ng=len(gens); H=gens.bus.values; pmax=gens.p_max_mw.values
print('sum pmax', pmax.sum())
G=np.zeros((24,ng))
for k,b in enumerate(H): G[b,k]=1
Am=A@G; Afix=-(A@loads); dcol=A[:,8]; L=lim.normal_mw.values
def feas(dc):
    Aeq=np.zeros((1,ng)); Aeq[0,:]=1.0
    Aub=np.vstack([Am,-Am]); bub=np.concatenate([L-Afix+dc*dcol, L+Afix-dc*dcol])
    r=linprog(np.zeros(ng),A_ub=Aub,b_ub=bub,A_eq=Aeq,b_eq=[tot+dc],bounds=[(0,p) for p in pmax],method='highs')
    return r.status
for dc in [414.7435, 414.7445, 414.75, 415.0, 414.74345, 414.74]:
    print(dc, feas(dc))
# exact optimum via bisection
lo,hi=400,600
for _ in range(60):
    mid=(lo+hi)/2
    if feas(mid)==0: lo=mid
    else: hi=mid
print('opt', repr(lo))