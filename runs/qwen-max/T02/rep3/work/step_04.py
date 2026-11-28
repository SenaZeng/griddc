code = '''
import pandapower as pp
import numpy as np, pandas as pd, json
from scipy.optimize import linprog

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
h = float(pd.read_csv('load_profile.csv').h.iloc[0])

# background loads at h
net.load.scaling = h
load_by_bus = net.load.groupby('bus').p_mw.sum() * h
buses = sorted(net.bus.index)
nb = len(buses); bidx = {b:i for i,b in enumerate(buses)}
Lvec = np.zeros(nb)
for b,p in load_by_bus.items(): Lvec[bidx[b]] = p
Ltot = Lvec.sum()

# zero out existing generation; ext_grid stays as numeric slack
net.gen.p_mw = 0.0
net.sgen.p_mw = 0.0

nl = len(net.line); nt = len(net.trafo)
def flows():
    pp.rundcpp(net)
    return np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])

base = flows()
M = np.zeros((nl+nt, nb))
for b in buses:
    idx = pp.create_load(net, bus=b, p_mw=-1.0, q_mvar=0.0)
    f = flows()
    M[:, bidx[b]] = f - base
    net.load.drop(idx, inplace=True)

# check branch order matches limits.csv
for i,r in limits.iterrows():
    if r.branch_id.startswith('line'):
        k = int(r.branch_id.split('_')[1])
        assert net.line.at[k,'from_bus']==r.from_bus and net.line.at[k,'to_bus']==r.to_bus
    else:
        k = int(r.branch_id.split('_')[1])
        assert net.trafo.at[k,'hv_bus']==r.from_bus and net.trafo.at[k,'lv_bus']==r.to_bus
assert nl+nt == len(limits)

ng = len(gens)
gcols = np.zeros((nl+nt, ng))
for j,r in gens.iterrows():
    gcols[:,j] = M[:, bidx[r.bus]]
dcol = M[:, bidx[8]]
lim = limits.normal_mw.values

# variables x = [g..., Pdc]
c = np.zeros(ng+1); c[-1] = -1.0
Aeq = np.zeros((1,ng+1)); Aeq[0,:ng]=1; Aeq[0,-1]=-1
beq = np.array([Ltot])
Aub = np.vstack([np.hstack([gcols, -dcol[:,None]]), np.hstack([-gcols, dcol[:,None]])])
bub = np.concatenate([lim - base, lim + base])
bounds = [(0.0, float(r.p_max_mw)) for _,r in gens.iterrows()] + [(0.0, None)]
res = linprog(c, A_ub=Aub, b_ub=bub, A_eq=Aeq, b_eq=beq, bounds=bounds, method='highs')
print(res.status, res.message)
Pdc = res.x[-1]
g = res.x[:ng]
print('Pdc =', Pdc, 'sum g =', g.sum(), 'Ltot =', Ltot)

dispatch = {r.gen_id: float(g[j]) for j,r in gens.iterrows()}

# verify with actual rundcpp
net2 = pp.from_json('network.json')
net2.load.scaling = h
net2.gen.p_mw = 0.0; net2.sgen.p_mw = 0.0
for j,r in gens.iterrows():
    gid = r.gen_id
    if gid.startswith('gen_'):
        net2.gen.at[int(gid.split('_')[1]),'p_mw'] = g[j]
    elif gid.startswith('sgen_'):
        net2.sgen.at[int(gid.split('_')[1]),'p_mw'] = g[j]
    else:
        net2.ext_grid.at[int(gid.split('_')[2]),'p_mw'] = g[j]
pp.create_load(net2, bus=8, p_mw=Pdc, q_mvar=0.0)
pp.rundcpp(net2)
f2 = np.concatenate([net2.res_line.p_from_mw.values, net2.res_trafo.p_hv_mw.values])
print('max loading ratio:', np.max(np.abs(f2)/lim))
print('ext_grid p from pf:', net2.res_ext_grid.p_mw.values, 'dispatch:', dispatch['ext_grid_0'])
print('balance check:', g.sum() - Ltot - Pdc)
fpred = base + gcols@g - dcol*Pdc
print('max |pred-actual| flow:', np.max(np.abs(fpred-f2)))

ans = {"value": float(Pdc), "dispatch": dispatch}
json.dump(ans, open('answer.json','w'), indent=1)
print(json.dumps(ans, indent=1))
'''
open('solve.py','w').write(code)
exec(code)