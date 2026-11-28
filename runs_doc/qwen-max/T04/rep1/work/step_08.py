import numpy as np, pandas as pd, json
from scipy.optimize import linprog
from scipy.sparse import lil_matrix, vstack, csr_matrix

lim = pd.read_csv('limits.csv'); gens = pd.read_csv('generators.csv')
import pandapower as pp
net = pp.from_json('network.json')
d = np.zeros(len(net.bus))
for _,r in net.load.iterrows(): d[int(r.bus)] += r.p_mw
d *= 1.0
ng = len(gens); nb = len(lim); nbus = len(d)
Gmap = np.zeros((nbus, ng))
for j,(_,r) in enumerate(gens.iterrows()): Gmap[int(r.bus), j] = 1.0
e1 = np.zeros(nbus); e1[1] = 1.0

S = np.load('sens.npz'); A0 = S['A0']
conts = json.load(open('conts.json'))['conts']
branches = []
for _,r in lim.iterrows():
    t,i = r.branch_id.split('_'); branches.append((t,int(i)))
normal = lim.normal_mw.values; emerg = lim.emergency_mw.values

nx = ng+1
# injection matrix: P = M @ x - d
M = np.hstack([Gmap, -e1[:,None]])

rows=[]; rhs=[]
# base
B = A0 @ M
rows += [B, -B]; rhs += [normal + A0@d, normal - A0@d]
for t,i in conts:
    Ac = S[f'{t}_{i}']
    keep = [k for k,(tt,ii) in enumerate(branches) if not (tt==t and ii==i)]
    Bc = Ac[keep] @ M
    rows += [Bc, -Bc]
    rhs += [emerg[keep] + Ac[keep]@d, emerg[keep] - Ac[keep]@d]

A_ub = csr_matrix(np.vstack(rows)); b_ub = np.concatenate(rhs)
# balance: sum g - Pdc = Ltot
A_eq = np.zeros((1,nx)); A_eq[0,:ng]=1; A_eq[0,ng]=-1
b_eq = np.array([d.sum()])
bounds = [(0, gens.p_max_mw[j]) for j in range(ng)] + [(0,None)]
c = np.zeros(nx); c[ng] = -1
res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method='highs')
print(res.status, res.message)
print('max Pdc =', res.x[ng])
disp = {gens.gen_id[j]: float(res.x[j]) for j in range(ng)}
print(disp)
print('sum g', sum(disp.values()), 'load+dc', d.sum()+res.x[ng])
json.dump({'value': float(res.x[ng]), 'dispatch': disp}, open('lp_solution.json','w'), indent=1)