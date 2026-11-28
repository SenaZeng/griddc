import pandapower as pp, pandas as pd, numpy as np, json

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv')
h = prof.sort_values('hour')['h'].values
T = len(h)

# map csv units to net tables
load0 = np.zeros(len(net.bus))
for _, r in net.load.iterrows():
    load0[int(r.bus)] += r.p_mw
L0 = load0.sum()
Ptot = gens.p_max_mw.sum()
gvec = np.zeros(len(net.bus))
for _, r in gens.iterrows():
    gvec[int(r.bus)] += r.p_max_mw / Ptot
print('L0', L0, 'Ptot', Ptot, 'gvec sum', gvec.sum())

# verify bus mapping
for _, r in gens.iterrows():
    gid = r.gen_id
    if gid.startswith('gen_'):
        assert int(net.gen.at[int(gid[4:]), 'bus']) == r.bus
    elif gid.startswith('sgen_'):
        assert int(net.sgen.at[int(gid[5:]), 'bus']) == r.bus
    else:
        assert int(net.ext_grid.at[0, 'bus']) == r.bus

def set_dispatch(total):
    # set gen/sgen p per rule A for total system load 'total'; ext_grid balances
    for _, r in gens.iterrows():
        gid = r.gen_id; p = r.p_max_mw * total / Ptot
        if gid.startswith('gen_'):
            net.gen.at[int(gid[4:]), 'p_mw'] = p
        elif gid.startswith('sgen_'):
            net.sgen.at[int(gid[5:]), 'p_mw'] = p
    # ext_grid gets remainder automatically

def flows():
    pp.rundcpp(net)
    f = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
    return f

# base: zero everything
net.load.p_mw = 0.0
set_dispatch(0.0)
f0 = flows()
print('f0 max abs', np.abs(f0).max())

# run A: h=1, x=0
net.load.p_mw = net.load.bus.map(lambda b: load0[int(b)]).values
set_dispatch(L0)
fA = flows()
print('ext_grid p (should be', 197*L0/Ptot, '):', net.res_ext_grid.p_mw.values)

# run B: h=0, x=1
net.load.p_mw = 0.0
pp.create_load(net, bus=0, p_mw=1.0)
set_dispatch(1.0)
fB = flows()
print('ext_grid p (should be', 197/Ptot, '):', net.res_ext_grid.p_mw.values)

# linearity check: h=0.7, x=50
net.load.p_mw = net.load.bus.map(lambda b: 0.7*load0[int(b)]).values
net.load.at[len(net.load)-1, 'p_mw'] = 50.0
set_dispatch(0.7*L0 + 50)
fchk = flows()
pred = f0 + 0.7*(fA-f0) + 50*(fB-f0)
print('linearity err', np.abs(fchk-pred).max())

# branch order check vs limits.csv
buses_from = list(net.line.from_bus.values.astype(int)) + list(net.trafo.hv_bus.values.astype(int))
buses_to = list(net.line.to_bus.values.astype(int)) + list(net.trafo.lv_bus.values.astype(int))
ids = [f'line_{i}' for i in net.line.index] + [f'trafo_{i}' for i in net.trafo.index]
lim_map = limits.set_index('branch_id')
for k, bid in enumerate(ids):
    assert lim_map.at[bid,'from_bus']==buses_from[k] and lim_map.at[bid,'to_bus']==buses_to[k], bid
lim = np.array([lim_map.at[bid,'normal_mw'] for bid in ids])

A = fA - f0
B = fB - f0
np.savez('model.npz', A=A, B=B, lim=lim, h=h, ids=np.array(ids))
print('A range', A.min(), A.max(), 'B range', B.min(), B.max())
print('max |h*A| vs lim violations at x=0:', np.max(np.abs(h[:,None]*A[None,:]) - lim[None,:]))