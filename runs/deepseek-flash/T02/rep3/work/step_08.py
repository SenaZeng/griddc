import pandas as pd, numpy as np, json
from scipy.optimize import linprog
A = np.load('A.npy')
gens = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv')
net_loads = pp_load = None
import pandapower as pp
net = pp.from_json('network.json')
loads = net.load.groupby('bus').p_mw.sum().reindex(range(len(net.bus)), fill_value=0.0).values
tot_load = loads.sum()
print('total load', tot_load)
ng = len(gens); bus = gens.bus.values; pmax = gens.p_max_mw.values
n = ng + 1  # + dc
G = np.zeros((len(net.bus), ng))
for k,b in enumerate(bus): G[b,k]=1.0
B = 8
# P = G p - loads - dc*e_8
c = np.zeros(n); c[-1] = -1.0
Aeq = np.zeros((1,n)); Aeq[0,:ng]=1.0; Aeq[0,-1]=-1.0
beq = np.array([tot_load])
# flows
Am = A @ G  # (38, ng)
Afix = -(A @ loads)
dcol = A[:,B]
# A@P = Am p + Afix - dc*dcol  in [-lim, lim]
lim_v = lim.normal_mw.values
Aub = np.zeros((2*38, n)); bub=np.zeros(2*38)
Aub[:38,:ng] = Am; Aub[:38,-1] = -dcol; bub[:38] = lim_v - Afix
Aub[38:,:ng] = -Am; Aub[38:,-1] = dcol; bub[38:] = lim_v + Afix
bounds = [(0,pm) for pm in pmax]+[(0,None)]
res = linprog(c, A_ub=Aub, b_ub=bub, A_eq=Aeq, b_eq=beq, bounds=bounds, method='highs')
print(res.status, res.message, res.fun)
x = res.x
print('dc =', x[-1])
for gid, p in zip(gens.gen_id, x[:ng]): print(gid, round(p,6))
P = Am@x[:ng] + Afix - x[-1]*dcol
print('max flow ratio', np.max(np.abs(P)/lim_v))
np.save('x.npy', x)