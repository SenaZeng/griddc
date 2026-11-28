import numpy as np, pandas as pd, pandapower as pp
from scipy.optimize import linprog
A=np.load('A.npy'); gens=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv')
net=pp.from_json('network.json')
loads=net.load.groupby('bus').p_mw.sum().reindex(range(24),fill_value=0.0).values
tot=loads.sum(); ng=len(gens); L=lim.normal_mw.values
G=np.zeros((24,ng))
for k,b in enumerate(gens.bus.values): G[b,k]=1
Am=A@G; Afix=-(A@loads); dcol=A[:,8]
dc=414.7435
# vars: p (ng), t ; maximize t s.t. Am p + Afix - dc*dcol <= L - t ; -(..) <= L - t
n=ng+1
c=np.zeros(n); c[-1]=-1
Aub=np.zeros((2*38,n)); bub=np.zeros(2*38)
Aub[:38,:ng]=Am; Aub[:38,-1]=1.0; bub[:38]=L-Afix+dc*dcol
Aub[38:,:ng]=-Am; Aub[38:,-1]=1.0; bub[38:]=L+Afix-dc*dcol
Aeq=np.zeros((1,n)); Aeq[0,:ng]=1.0
r=linprog(c,A_ub=Aub,b_ub=bub,A_eq=Aeq,b_eq=[tot+dc],bounds=[(0,m) for m in gens.p_max_mw.values]+[(None,None)],method='highs')
print(r.status, 'max min margin', r.x[-1])
print('gen_2', r.x[2], np.round(r.x[:ng],4))
