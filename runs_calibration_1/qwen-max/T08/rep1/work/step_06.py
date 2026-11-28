import pandapower as pp, numpy as np, pandas as pd, json

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv')
task = json.load(open('task.json'))
T = task['hours']; dc_bus = task['bus']; phi=task['phi']; rho=task['rho']; D=task['D']
nb = len(net.bus)
buses = list(net.bus.index)

# base load per bus (h=1)
load_base = np.zeros(nb)
for b,p in zip(net.load.bus, net.load.p_mw*net.load.scaling):
    load_base[b] += p
Lbase = load_base.sum()

# gen share per bus
Gtot = gens.p_max_mw.sum()
share = np.zeros(nb)
for b,p in zip(gens.bus, gens.p_max_mw):
    share[b] += p/Gtot
print('Lbase', Lbase, 'Gtot', Gtot)

u = share*Lbase - load_base          # injection per unit h
v = share.copy(); v[dc_bus] -= 1.0   # injection per unit Pdc
print('sum u', u.sum(), 'sum v', v.sum())

def flows_for(w):
    n = pp.from_json('network.json')
    n.load.p_mw = 0.0
    n.gen.p_mw = 0.0
    n.sgen.p_mw = 0.0
    # realize injection w via sgen (positive) and load (negative)
    for b in buses:
        if w[b] > 0:
            pp.create_sgen(n, bus=b, p_mw=w[b])
        elif w[b] < 0:
            pp.create_load(n, bus=b, p_mw=-w[b])
    pp.rundcpp(n)
    f = np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])
    return f

Fu = flows_for(u)
Fv = flows_for(v)

# check branch ordering matches limits.csv
for i,row in limits.iterrows():
    kind, idx = row.branch_id.split('_'); idx=int(idx)
    if kind=='line':
        fb, tb = net.line.at[idx,'from_bus'], net.line.at[idx,'to_bus']
    else:
        fb, tb = net.trafo.at[idx,'hv_bus'], net.trafo.at[idx,'lv_bus']
    assert (fb,tb)==(row.from_bus,row.to_bus), row.branch_id
lim = limits.normal_mw.values
h = prof.h.values
np.save('Fu.npy',Fu); np.save('Fv.npy',Fv)
print('Fu',Fu)
print('Fv',Fv)