import json
solver = r'''
"""T03: max data-center load at bus 1 with rule-A proportional dispatch,
DC power flow (pandapower.rundcpp), normal + N-1 (preventive) security."""
import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json

UNITS = pd.read_csv('generators.csv')      # all units, incl. sgen_* and ext_grid_*
LIM   = pd.read_csv('limits.csv').set_index('branch_id')
H     = float(pd.read_csv('load_profile.csv').h.iloc[0])   # T=1
BUS_DC= 1
base  = pp.from_json('network.json')
L0    = base.load.p_mw.sum()*H
PTOT  = UNITS.p_max_mw.sum()
BR    = list(LIM.index)

def make_net(Pdc, out=None):
    net = pp.from_json('network.json')
    total = L0 + Pdc                                   # rule 4 / rule A scaling
    net.load['p_mw'] = net.load.p_mw*H
    net.load.loc[net.load.bus == BUS_DC, 'p_mw'] += Pdc
    # all units become fixed injections; the (dummy) slack absorbs ~0
    net.ext_grid.drop(net.ext_grid.index, inplace=True)
    pp.create_ext_grid(net, bus=12, vm_pu=1.0)
    net.gen['p_mw'] = 0.0; net.sgen['p_mw'] = 0.0
    for _, u in UNITS.iterrows():
        p = u.p_max_mw*total/PTOT                      # rule A
        kind, idx = u.gen_id.rsplit('_', 1); idx = int(idx)
        if kind == 'gen':    net.gen.at[idx, 'p_mw'] = p
        elif kind == 'sgen': net.sgen.at[idx, 'p_mw'] = p
        else:                pp.create_sgen(net, bus=int(u.bus), p_mw=p)
    if out is not None:
        kind, idx = out.rsplit('_', 1); idx = int(idx)
        if kind == 'line':  net.line.at[idx, 'in_service'] = False
        else:               net.trafo.at[idx, 'in_service'] = False
    return net

def flows(Pdc, out=None):
    net = make_net(Pdc, out); pp.rundcpp(net)
    f = {f'line_{i}': net.res_line.at[i, 'p_from_mw'] for i in net.line.index}
    f.update({f'trafo_{i}': net.res_trafo.at[i, 'p_hv_mw'] for i in net.trafo.index})
    return f

def connected(out):
    g = nx.Graph(); g.add_nodes_from(base.bus.index)
    for i, r in base.line.iterrows():
        if f'line_{i}' != out: g.add_edge(int(r.from_bus), int(r.to_bus))
    for i, r in base.trafo.iterrows():
        if f'trafo_{i}' != out: g.add_edge(int(r.hv_bus), int(r.lv_bus))
    return nx.is_connected(g)

lo, hi = 0.0, np.inf
binder = None
for out in [None] + BR:
    if out is not None and not connected(out):
        continue                                        # islanding N-1 -> ignored
    f0 = flows(0.0, out); f1 = flows(100.0, out)
    for b in BR:
        a = f0[b]; k = (f1[b]-f0[b])/100.0              # flow = a + k*Pdc (linear)
        lim = LIM.loc[b, 'normal_mw'] if out is None else LIM.loc[b, 'emergency_mw']
        if abs(k) < 1e-12:
            assert abs(a) <= lim + 1e-9
            continue
        x_lo, x_hi = sorted([(-lim-a)/k, (lim-a)/k])
        if x_lo > lo: lo, binder_lo = x_lo, (out, b)
        if x_hi < hi: hi, binder = x_hi, (out, b)
print('lower bound on Pdc:', lo, ' upper bound:', hi, ' binding:', binder)
ans = float(min(hi, max(lo, 0.0)))
json.dump({"value": round(ans, 3)}, open('answer.json', 'w'))
print(open('answer.json').read())
'''
open('solve.py','w').write(solver)
exec(compile(solver,'solve.py','exec'))
