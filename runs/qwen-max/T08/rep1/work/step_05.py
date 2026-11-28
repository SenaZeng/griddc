import pandapower as pp, pandas as pd, numpy as np

gens = pd.read_csv('generators.csv')
net0 = pp.from_json('network.json')
load_bus = net0.load.groupby('bus').p_mw.sum()
base_load = np.zeros(len(net0.bus))
for b,v in load_bus.items():
    base_load[net0.bus.index.get_loc(b)] = v
L = base_load.sum()
pmax_total = gens.p_max_mw.sum()
alloc_bus = np.zeros(len(net0.bus))
for _,g in gens.iterrows():
    alloc_bus[net0.bus.index.get_loc(g.bus)] += g.p_max_mw/pmax_total

def setup(h, dc):
    n = pp.from_json('network.json')
    n.load.p_mw = n.load.p_mw * h
    n.load.scaling = 1.0
    n.gen.p_mw = 0.0; n.sgen.p_mw = 0.0
    n.gen.vm_pu = 1.0; n.ext_grid.vm_pu = 1.0
    total = h*L + dc
    for _,g in gens.iterrows():
        pid, bus, pm = g.gen_id, g.bus, g.p_max_mw
        p = pm/pmax_total*total
        if pid.startswith('gen_'):
            n.gen.at[int(pid.split('_')[1]), 'p_mw'] = p
        elif pid.startswith('sgen_'):
            n.sgen.at[int(pid.split('_')[1]), 'p_mw'] = p
        else:
            pp.create_gen(n, bus=bus, p_mw=p, vm_pu=1.0)
    if dc != 0:
        pp.create_load(n, bus=22, p_mw=dc, q_mvar=0.0)
    return n

def flows(n):
    pp.rundcpp(n)
    return np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])

fA = flows(setup(1.0, 0.0))
fB = flows(setup(0.0, 1.0))
f_test = flows(setup(0.7, 30.0))
print('superposition max err', np.max(np.abs(f_test - (0.7*fA + 30.0*fB))))
np.save('fA.npy', fA); np.save('fB.npy', fB)
print('fA', np.round(fA,3))
print('fB', np.round(fB,4))