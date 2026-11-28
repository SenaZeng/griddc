import pandapower as pp, pandas as pd, numpy as np, json

net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv')
h = prof['h'].values
T = len(h)
base_load = net0.load.p_mw.values.copy()
load_bus = net0.load.bus.values.copy()
L0 = base_load.sum()
Ptot = gens.p_max_mw.sum()
print('L0', L0, 'Ptot', Ptot)

# map gen rows to net tables
def setup(net, hh, pdc):
    net.load.p_mw = base_load*hh
    net.load.scaling = 1.0
    # extra DC load at bus 6
    if 'dc' in net and len(net['dc']):
        pass
    G = hh*L0 + pdc
    for _, r in gens.iterrows():
        gid = r.gen_id; pm = r.p_max_mw
        if gid.startswith('sgen_'):
            net.sgen.at[int(gid.split('_')[1]), 'p_mw'] = pm*G/Ptot
        elif gid.startswith('gen_'):
            net.gen.at[int(gid.split('_')[1]), 'p_mw'] = pm*G/Ptot
        elif gid.startswith('ext_grid_'):
            pass  # slack takes remainder
    # dc load: use a load row appended once
    return net

def flows(net):
    pp.rundcpp(net)
    f = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
    return f, net.res_ext_grid.p_mw.values.copy()

def run_case(hh, pdc):
    net = pp.from_json('network.json')
    setup(net, hh, pdc)
    if pdc != 0:
        pp.create_load(net, bus=6, p_mw=pdc, q_mvar=0.0)
    f, eg = flows(net)
    return f, eg

c, eg0 = run_case(0.0, 0.0)
f10, eg10 = run_case(1.0, 0.0)
f01, eg01 = run_case(0.0, 1.0)
A = f10 - c
B = f01 - c
print('c max abs', np.abs(c).max())
print('ext_grid shares:', eg0, eg10, eg01, 'expected', 197/Ptot*L0, 197/Ptot)

# verify linearity
rng = np.random.default_rng(0)
for _ in range(5):
    hh = rng.uniform(0.3,1.0); pdc = rng.uniform(0,300)
    f, eg = run_case(hh, pdc)
    pred = c + hh*A + pdc*B
    print('err', np.abs(f-pred).max(), 'eg err', abs(eg[0]-197/Ptot*(hh*L0+pdc)))

np.savez('sens.npz', c=c, A=A, B=B, h=h, lim=limits.normal_mw.values, L0=L0, Ptot=Ptot)
print('B range', B.min(), B.max())
print('A range', A.min(), A.max())