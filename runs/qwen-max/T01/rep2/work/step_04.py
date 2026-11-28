import pandapower as pp, pandas as pd, numpy as np, json

gens = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
h = float(pd.read_csv('load_profile.csv').h.iloc[0])

def build(P):
    net = pp.from_json('network.json')
    # loads scaled
    net.load.p_mw = net.load.p_mw * h
    net.load.scaling = 1.0
    L = net.load.p_mw.sum()
    Ptot = gens.p_max_mw.sum()
    r = (L + P) / Ptot
    # set gen/sgen per csv
    for _, g in gens.iterrows():
        gid = g.gen_id
        if gid.startswith('gen_'):
            i = int(gid.split('_')[1])
            assert net.gen.at[i,'bus'] == g.bus
            net.gen.at[i,'p_mw'] = g.p_max_mw * r
            net.gen.at[i,'scaling'] = 1.0
        elif gid.startswith('sgen_'):
            i = int(gid.split('_')[1])
            assert net.sgen.at[i,'bus'] == g.bus
            net.sgen.at[i,'p_mw'] = g.p_max_mw * r
            net.sgen.at[i,'scaling'] = 1.0
        elif gid.startswith('ext_grid_'):
            i = int(gid.split('_')[2])
            assert net.ext_grid.at[i,'bus'] == g.bus
            # slack: injection determined by balance = pmax*r automatically
    pp.create_load(net, bus=8, p_mw=P, q_mvar=0.0)
    pp.rundcpp(net)
    f = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
    slack = net.res_ext_grid.p_mw.values[0]
    return f, L, Ptot, slack, net

f0, L, Ptot, s0, net0 = build(0.0)
f1, _, _, s1, _ = build(1.0)
sens = f1 - f0
print('L =', L, 'Ptot =', Ptot, 'slack0 =', s0, 'slack sens =', s1-s0, 'expected ext share', 197/Ptot)

# branch order: line_0..line_32 then trafo_0..trafo_4 matches limits.csv order?
print(lim.branch_id.tolist())
limits = lim.normal_mw.values
assert len(limits) == len(f0)
# verify order
names = ['line_%d'%i for i in net0.line.index] + ['trafo_%d'%i for i in net0.trafo.index]
assert names == lim.branch_id.tolist()

upper = []
for i in range(len(f0)):
    a, b, c = f0[i], sens[i], limits[i]
    # -c <= a + b P <= c
    bounds = []
    if b > 1e-12:
        bounds.append((c - a)/b)
    elif b < -1e-12:
        bounds.append((-c - a)/b)
    else:
        assert abs(a) <= c + 1e-9, (names[i], a, c)
    if bounds:
        upper.append((min(bounds), names[i]))
upper.sort()
print(upper[:6])
Pcap = Ptot - L
print('Pcap =', Pcap)
Pmax = min(Pcap, upper[0][0])
print('Pmax =', Pmax, 'binding:', upper[0] if upper[0][0]<Pcap else 'capacity')

# verify at Pmax
fv, _, _, sv, netv = build(Pmax)
util = np.abs(fv)/limits
print('max util at Pmax:', util.max(), names[int(util.argmax())])
print('slack at Pmax:', sv, 'rule A ext:', 197*(L+Pmax)/Ptot)
json.dump({'value': round(float(Pmax), 4)}, open('answer.json','w'))
print(open('answer.json').read())