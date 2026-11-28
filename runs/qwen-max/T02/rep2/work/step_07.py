script = '''# T02: maximize data-center power at bus 8, DC flow, rule B, normal limits, T=1
import pandapower as pp, pandas as pd, numpy as np, json
from scipy.optimize import linprog

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
h = float(pd.read_csv('load_profile.csv').h.iloc[0])
dcbus = json.load(open('task.json'))['bus']

buses = list(net.bus.index); bidx = {b:i for i,b in enumerate(buses)}; nb = len(buses)
load = np.zeros(nb)
for _,r in net.load.iterrows():
    if r.in_service: load[bidx[r.bus]] += h*r.p_mw*r.scaling

branches = []
for _,r in limits.iterrows():
    kind, idx = r.branch_id.split('_'); branches.append((kind, int(idx)))
nbr = len(branches)
def flows(net):
    return np.array([net.res_line.at[i,'p_from_mw'] if k=='line' else net.res_trafo.at[i,'p_hv_mw']
                     for k,i in branches])

# PTDF via pandapower rundcpp linearization (unit injection per bus, slack=ext_grid)
net.load['p_mw']=0.0; net.gen['p_mw']=0.0; net.sgen['p_mw']=0.0
PTDF = np.zeros((nbr, nb))
for i,b in enumerate(buses):
    lid = pp.create_load(net, bus=b, p_mw=-1.0)
    pp.rundcpp(net); PTDF[:,i] = flows(net); net.load.drop(lid, inplace=True)

G = np.zeros((nb, len(gens)))
for j,(_,r) in enumerate(gens.iterrows()): G[bidx[r.bus], j] = 1.0
lim = limits.normal_mw.values
n = len(gens)+1                       # x = [g..., Pdc]
c = np.zeros(n); c[-1] = -1.0         # maximize Pdc
Aeq = np.ones((1,n)); Aeq[0,-1] = -1.0; beq = [load.sum()]
M = PTDF @ G; d = -PTDF[:, bidx[dcbus]]; base = PTDF @ load
Aub = np.vstack([np.hstack([M, d[:,None]]), np.hstack([-M, -d[:,None]])])
bub = np.concatenate([lim+base, lim-base])
bounds = [(0,p) for p in gens.p_max_mw.values] + [(0,None)]
res = linprog(c, A_ub=Aub, b_ub=bub, A_eq=Aeq, b_eq=beq, bounds=bounds, method='highs')
assert res.status==0
Pdc = float(res.x[-1]); g = res.x[:-1]
dispatch = {gid: float(max(0.0, round(v,6))) for gid,v in zip(gens.gen_id, g)}

# verify with rundcpp
net2 = pp.from_json('network.json')
net2.load['p_mw'] *= h
pp.create_load(net2, bus=dcbus, p_mw=Pdc)
for _,r in gens.iterrows():
    kind, idx = r.gen_id.rsplit('_',1); idx=int(idx)
    if kind=='gen': net2.gen.at[idx,'p_mw'] = dispatch[r.gen_id]
    elif kind=='sgen': net2.sgen.at[idx,'p_mw'] = dispatch[r.gen_id]
pp.rundcpp(net2)
assert abs(net2.res_ext_grid.p_mw.iloc[0] - dispatch['ext_grid_0']) < 1e-6
for _,r in limits.iterrows():
    kind, idx = r.branch_id.split('_'); idx=int(idx)
    f = net2.res_line.at[idx,'p_from_mw'] if kind=='line' else net2.res_trafo.at[idx,'p_hv_mw']
    assert abs(f) <= r.normal_mw + 1e-6, r.branch_id
assert abs(sum(dispatch.values()) - (load.sum()+Pdc)) < 1e-6

json.dump({'value': round(Pdc,6), 'dispatch': dispatch}, open('answer.json','w'), indent=1)
print('Pdc max =', round(Pdc,6), 'MW; verified.')
'''
open('solve.py','w').write(script)
import subprocess
print(subprocess.run(['python','solve.py'],capture_output=True,text=True).stdout)
print(open('answer.json').read())