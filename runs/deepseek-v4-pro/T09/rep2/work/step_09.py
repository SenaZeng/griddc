import numpy as np, pandas as pd, pandapower as pp, json
from scipy.optimize import linprog

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
lims = pd.read_csv('limits.csv')
lp = pd.read_csv('load_profile.csv')
A = np.load('A.npy')
buses = list(net.bus.index)
S = gens['p_max_mw'].sum()
G = gens.groupby('bus')['p_max_mw'].sum().to_dict()
L = net.load.groupby('bus')['p_mw'].sum()
B = L.sum()
Ldict = L.to_dict()
H = np.array([G.get(b,0.0)/S*B - Ldict.get(b,0.0) for b in buses])
D = np.array([G.get(b,0.0)/S - (1.0 if b==0 else 0.0) for b in buses])
alpha = A @ H
beta = A @ D
h = lp['h'].values
T = len(h)
limits = lims['normal_mw'].values

print('B', B, 'S', S)
print('alpha range', alpha.min(), alpha.max())
print('beta range', beta.min(), beta.max())
# rigid max: for each l,t, |alpha_l*h_t + beta_l*P| <= limit_l
candidates=[]
for l in range(len(limits)):
    a=alpha[l]; b=beta[l]; Llim=limits[l]
    for ht in h:
        if abs(b)>1e-12:
            # P <= (Llim - a*ht)/b if b>0, and P <= (Llim + a*ht)/(-b) for lower if b<0
            p_ub = (Llim - a*ht)/b if b>0 else (-Llim - a*ht)/b  # wait derive
            # Actually constraints: b*P <= Llim - a*ht  and -b*P <= Llim + a*ht.
            if b>0:
                candidates.append((Llim - a*ht)/b)
            else:
                candidates.append((-Llim - a*ht)/b)
        else:
            if abs(a*ht)>Llim+1e-9:
                print('infeasible at l', l)
            # no P constraint
# gen cap: P <= S - B*ht for all ht
for ht in h:
    candidates.append(S - B*ht)
rigid = np.min(candidates)
# also P>=0, no issue
print('candidate min', rigid)
# find binding branch/hour
vals = []
for l in range(len(limits)):
    a=alpha[l]; b=beta[l]; Llim=limits[l]
    for ht in h:
        if b>0:
            vals.append((Llim - a*ht)/b)
        elif b<0:
            vals.append((-Llim - a*ht)/b)
i = np.argmin(vals)
# reconstruct binding
print('binding candidate index', i, 'val', vals[i])
# compute count and line
idx=0
for l in range(len(limits)):
    b=beta[l]
    for ht in h:
        if abs(b)>1e-12:
            if i==idx:
                print('binding branch', l, lims.branch_id[l], 'h', ht, 'alpha', alpha[l], 'beta', beta[l], 'limit', limits[l])
            idx+=1
print('gen cap min', min(S - B*h for h in h))
np.save('alpha.npy', alpha); np.save('beta.npy', beta); np.save('h.npy', h); np.save('limits.npy', limits)
print('saved arrays')
