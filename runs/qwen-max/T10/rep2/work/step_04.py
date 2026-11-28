import pandapower as pp, pandas as pd, numpy as np, json

net = pp.from_json('network.json')
limits = pd.read_csv('limits.csv')
gens = pd.read_csv('generators.csv')
prof = pd.read_csv('load_profile.csv')
h = prof['h'].values
T = len(h)
nb = len(net.bus)

# branch ordering per limits.csv
def branch_flow(net):
    f = []
    for bid in limits.branch_id:
        typ, idx = bid.split('_'); idx = int(idx)
        if typ == 'line':
            f.append(net.res_line.loc[idx, 'p_from_mw'])
        else:
            f.append(net.res_trafo.loc[idx, 'p_hv_mw'])
    return np.array(f)

# zero everything
net.load.p_mw = 0.0
net.gen.p_mw = 0.0
net.sgen.p_mw = 0.0

nl = len(limits)
PTDF = np.zeros((nl, nb))
tmp = pp.create_load(net, bus=0, p_mw=1.0)
for k in range(nb):
    net.load.at[tmp, 'bus'] = k
    net.load.at[tmp, 'p_mw'] = 1.0
    pp.rundcpp(net)
    PTDF[:, k] = -branch_flow(net)   # injection at k, withdrawal at slack
pp.drop_elements_simple(net, 'load', [tmp]) if hasattr(pp,'drop_elements_simple') else net.load.drop([tmp], inplace=True)

# sanity: PTDF row for slack column ~ 0
print('max abs slack col', np.abs(PTDF[:,12]).max())

pmax = gens.p_max_mw.values
alpha = np.zeros(nb)
for b, pm in zip(gens.bus.values, pmax):
    alpha[b] += pm / pmax.sum()
load_bus = np.zeros(nb)
for b, p in zip(net.load.bus.values, net.load.p_mw.values):
    load_bus[b] += p
# reload original loads
net0 = pp.from_json('network.json')
load_bus = np.zeros(nb)
for b, p in zip(net0.load.bus.values, net0.load.p_mw.values):
    load_bus[b] += p
L1 = load_bus.sum()
print('sum pmax', pmax.sum(), 'L1', L1)

inj_h1 = alpha*L1 - load_bus
inj_x = alpha.copy(); inj_x[6] -= 1.0
A = PTDF @ inj_h1
B = PTDF @ inj_x
print('sum inj_h1', inj_h1.sum(), 'sum inj_x', inj_x.sum())

# verify against direct rundcpp
rng = np.random.default_rng(0)
net.load.p_mw = 0.0; net.gen.p_mw = 0.0; net.sgen.p_mw = 0.0
dcload = pp.create_load(net, bus=6, p_mw=0.0)
gen_elems = []
for b in gens.bus.values:
    pass
# set injections via sgen per bus (create one sgen per bus with injection alpha*(L1*h+x))
sg = []
for b in range(nb):
    sg.append(pp.create_sgen(net, bus=b, p_mw=0.0))
maxerr = 0
for trial in range(10):
    hh = rng.uniform(0.3, 1.0); x = rng.uniform(0, 300)
    net.load.p_mw = 0.0
    # set background loads
    for i in net0.load.index:
        pass
    # recreate loads: easier set net.load from net0 then scale
    net.load = net0.load.copy()
    net.load.p_mw = net0.load.p_mw.values * hh
    net.load.at[dcload,'bus']=6; net.load.at[dcload,'p_mw']=x
    for j,b in enumerate(range(nb)):
        net.sgen.at[sg[j],'p_mw'] = alpha[b]*(L1*hh + x)
    net.gen.p_mw = 0.0
    pp.rundcpp(net)
    f = branch_flow(net)
    pred = hh*A + x*B
    maxerr = max(maxerr, np.abs(f-pred).max())
    print('ext_grid p', net.res_ext_grid.p_mw.values)
print('max flow err', maxerr)

np.savez('model.npz', A=A, B=B, h=h, F=limits.normal_mw.values, T=T, L1=L1)
print('A range', A.min(), A.max(), 'B range', B.min(), B.max())