import pandapower as pp, pandas as pd, numpy as np, json

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv')

# base load per bus
load_bus = net.load.groupby('bus').p_mw.sum()
base_load = np.zeros(len(net.bus))
for b,v in load_bus.items():
    base_load[net.bus.index.get_loc(b)] = v
L = base_load.sum()
print('total base load', L)

pmax_total = gens.p_max_mw.sum()
print('total pmax', pmax_total)
# allocation per MW of total demand
alloc_bus = np.zeros(len(net.bus))
for _,g in gens.iterrows():
    alloc_bus[net.bus.index.get_loc(g.bus)] += g.p_max_mw/pmax_total
print('alloc sum', alloc_bus.sum())

vA = alloc_bus*L - base_load          # injection per unit h (DC=0)
vB = alloc_bus.copy(); vB[net.bus.index.get_loc(22)] -= 1.0  # per MW DC (h=0)
print('balance A,B:', vA.sum(), vB.sum())

def setup(h, dc):
    n = pp.from_json('network.json')
    n.load.p_mw = n.load.p_mw * h
    n.load.scaling = 1.0
    # zero all existing generation
    n.gen.p_mw = 0.0
    n.sgen.p_mw = 0.0
    total = h*L + dc
    for _,g in gens.iterrows():
        pid, bus, pm = g.gen_id, g.bus, g.p_max_mw
        p = pm/pmax_total*total
        if pid.startswith('gen_'):
            n.gen.at[int(pid.split('_')[1]), 'p_mw'] = p
        elif pid.startswith('sgen_'):
            n.sgen.at[int(pid.split('_')[1]), 'p_mw'] = p
        elif pid.startswith('ext_grid_'):
            # ext_grid is slack in dcpp; represent its dispatch as a gen
            pp.create_gen(n, bus=bus, p_mw=p, vm_pu=1.0)
    if dc != 0:
        pp.create_load(n, bus=22, p_mw=dc, q_mvar=0.0)
    return n

def flows(n):
    pp.rundcpp(n)
    f = np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])
    return f

fA = flows(setup(1.0, 0.0))
fB = flows(setup(0.0, 1.0))
# superposition check
f_test = flows(setup(0.7, 30.0))
err = np.max(np.abs(f_test - (0.7*fA + 30.0*fB)))
print('superposition max err', err)

np.save('fA.npy', fA); np.save('fB.npy', fB)
print('fA', np.round(fA,3))
print('fB', np.round(fB,4))