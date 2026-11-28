import pandapower as pp, pandas as pd, numpy as np, warnings, json
warnings.filterwarnings('ignore')

gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
Pmax_total = gens['p_max_mw'].sum()
net0 = pp.from_json('network.json')
load_total = net0.load.p_mw.sum()
cap = Pmax_total - load_total
print('Pmax_total', Pmax_total, 'load_total', load_total, 'cap', cap)

def build_and_get_signed(pdc):
    net = pp.from_json('network.json')
    pp.create_load(net, bus=8, p_mw=pdc, q_mvar=0, name='dc', in_service=True)
    D = load_total + pdc
    k = D / Pmax_total
    for _, row in gens.iterrows():
        gid = row['gen_id']
        p = row['p_max_mw'] * k
        if gid.startswith('gen_'):
            net.gen.at[int(gid.split('_')[1]), 'p_mw'] = p
        elif gid.startswith('sgen_'):
            net.sgen.at[int(gid.split('_')[1]), 'p_mw'] = p
    pp.rundcpp(net, init='flat')
    signed = {}
    for idx in net.line.index:
        signed[f'line_{idx}'] = net.res_line.at[idx, 'p_from_mw']
    for idx in net.trafo.index:
        signed[f'trafo_{idx}'] = net.res_trafo.at[idx, 'p_hv_mw']
    return signed, net

s0, net0 = build_and_get_signed(0)
s1, net1 = build_and_get_signed(1)
print('ext0', net0.res_ext_grid.p_mw[0], 'expected', 197*load_total/Pmax_total)
print('ext1', net1.res_ext_grid.p_mw[0], 'expected', 197*(load_total+1)/Pmax_total)
print('total load0', net0.load.p_mw.sum(), 'total gen0', net0.res_gen.p_mw.sum()+net0.res_sgen.p_mw.sum()+net0.res_ext_grid.p_mw.sum())

p_low = 0.0
p_high = cap
for name, lim in limits.set_index('branch_id')['normal_mw'].items():
    a = s0[name]
    b = (s1[name] - s0[name]) / 1.0
    if abs(b) < 1e-12:
        if abs(a) > lim + 1e-9:
            print('infeasible at 0', name, a, lim)
        continue
    lo, hi = sorted([(-lim - a)/b, (lim - a)/b])
    p_low = max(p_low, lo)
    p_high = min(p_high, hi)
print('interval', p_low, p_high)

p_star = p_high
signed, net = build_and_get_signed(p_star)
viol = []
for name, lim in limits.set_index('branch_id')['normal_mw'].items():
    f = abs(signed[name])
    if f > lim + 1e-7:
        viol.append((name, f, lim, f-lim))
print('p_star', p_star)
print('viol', viol[:20])
bind = [(name, abs(signed[name]), lim) for name, lim in limits.set_index('branch_id')['normal_mw'].items() if abs(abs(signed[name])-lim) < 0.1]
print('binding', bind)
D = load_total + p_star
k = D / Pmax_total
print('D', D, 'k', k)
print('ext expected', 197*k, 'ext actual', net.res_ext_grid.p_mw[0])
print('non-slack gen sum', net.res_gen.p_mw.sum()+net.res_sgen.p_mw.sum(), 'expected', (Pmax_total-197)*k)
print('load bus 8 total', net.load[net.load.bus==8].p_mw.sum())
