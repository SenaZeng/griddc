import pandapower as pp, pandas as pd, numpy as np, json
from scipy.optimize import linprog

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
h = float(pd.read_csv('load_profile.csv').h.iloc[0])
task = json.load(open('task.json'))
dcbus = task['bus']

nb = len(net.bus)
buses = list(net.bus.index)
bidx = {b:i for i,b in enumerate(buses)}

# base load per bus
load0 = np.zeros(nb)
for _,r in net.load.iterrows():
    if r.in_service:
        load0[bidx[r.bus]] += r.p_mw * r.scaling
load = h*load0
print('total load', load.sum())

# branch list matching limits.csv
branches = []
for _,r in limits.iterrows():
    kind, idx = r.branch_id.split('_'); idx=int(idx)
    if kind=='line':
        el = net.line.loc[idx]
        assert el.from_bus==r.from_bus and el.to_bus==r.to_bus
        branches.append(('line', idx))
    else:
        el = net.trafo.loc[idx]
        assert el.hv_bus==r.from_bus and el.lv_bus==r.to_bus
        branches.append(('trafo', idx))
nbr = len(branches)

def flows(net):
    f = np.empty(nbr)
    for j,(k,idx) in enumerate(branches):
        if k=='line':
            f[j] = net.res_line.at[idx,'p_from_mw']
        else:
            f[j] = net.res_trafo.at[idx,'p_hv_mw']
    return f

# build PTDF: unit injection at each bus (slack = ext_grid bus 12)
net.load['p_mw'] = 0.0
net.gen['p_mw'] = 0.0
net.sgen['p_mw'] = 0.0
PTDF = np.zeros((nbr, nb))
for i,b in enumerate(buses):
    lid = pp.create_load(net, bus=b, p_mw=-1.0)
    pp.rundcpp(net)
    PTDF[:,i] = flows(net)
    net.load.drop(lid, inplace=True)
np.save('ptdf.npy', PTDF); np.save('load.npy', load)

# generator incidence
G = np.zeros((nb, len(gens)))
for j,(_,r) in enumerate(gens.iterrows()):
    G[bidx[r.bus], j] = 1.0
pmax = gens.p_max_mw.values
lim = limits.normal_mw.values

# variables x = [g..., Pdc]
n = len(gens)+1
c = np.zeros(n); c[-1] = -1.0
Aeq = np.ones((1,n)); Aeq[0,-1] = -1.0
beq = np.array([load.sum()])
# flow = PTDF @ (G g - load - Pdc*e8)
M = PTDF @ G
d = -PTDF[:, bidx[dcbus]]
base = PTDF @ load
Aub = np.vstack([np.hstack([M, d[:,None]]), np.hstack([-M, -d[:,None]])])
bub = np.concatenate([lim + base, lim - base])
bounds = [(0, p) for p in pmax] + [(0, None)]
res = linprog(c, A_ub=Aub, b_ub=bub, A_eq=Aeq, b_eq=beq, bounds=bounds, method='highs')
print(res.status, res.message)
Pdc = res.x[-1]
g = res.x[:-1]
print('Pdc =', Pdc)
dispatch = {gid: float(v) for gid,v in zip(gens.gen_id, g)}
print(dispatch)
json.dump({'value': float(Pdc), 'dispatch': dispatch}, open('answer_draft.json','w'), indent=1)