import pandapower as pp, numpy as np, pandas as pd, json

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv')
h = prof['h'].values
nbus = len(net.bus)

Gtot = gens['p_max_mw'].sum()
pmax_bus = np.zeros(nbus)
for b,p in zip(gens['bus'], gens['p_max_mw']): pmax_bus[b]+=p
L_bus = np.zeros(nbus)
for b,p in zip(net.load.bus, net.load.p_mw*net.load.scaling): L_bus[b]+=p
Ltot = L_bus.sum()
print('Gtot',Gtot,'Ltot',Ltot,'h range',h.min(),h.max())

v1 = pmax_bus/Gtot*Ltot - L_bus
v2 = pmax_bus/Gtot.copy() if False else pmax_bus/Gtot
v2 = v2.copy(); v2[6]-=1.0
print('sum v1',v1.sum(),'sum v2',v2.sum())

# clean net for injection experiments
m = pp.from_json('network.json')
m.load = m.load.iloc[0:0]
m.gen = m.gen.iloc[0:0]
m.sgen = m.sgen.iloc[0:0]
m.ext_grid['p_mw']=0.0
for b in range(nbus):
    pp.create_load(m, bus=b, p_mw=0.0, q_mvar=0.0)

def flows(v):
    m.load['p_mw'] = -v
    pp.rundcpp(m)
    f = np.concatenate([m.res_line.p_from_mw.values, m.res_trafo.p_hv_mw.values])
    return f

# order branches as lines then trafos, matching limits.csv order? check
ids = [f'line_{i}' for i in net.line.index] + [f'trafo_{i}' for i in net.trafo.index]
print(ids == list(lim.branch_id))
A = flows(v1)
B = flows(v2)
limits = lim.normal_mw.values

# bounds on P
up = np.inf; lo = -np.inf
worst=None
for bi in range(len(ids)):
    for t in range(len(h)):
        a = h[t]*A[bi]; b=B[bi]; L=limits[bi]
        if abs(b) < 1e-12:
            if abs(a) > L+1e-9:
                print('INFEASIBLE base', ids[bi], t, a, L)
            continue
        p1 = (L-a)/b; p2 = (-L-a)/b
        u,l = max(p1,p2), min(p1,p2)
        if u < up: up=u; worst=(ids[bi],t+1,h[t],a,b,L)
        lo = max(lo,l)
print('upper',up,'lower',lo,'worst',worst)
Pmax = min(up, Gtot - h.max()*Ltot)
print('gen cap', Gtot - h.max()*Ltot)
print('Pmax', Pmax)
json.dump({'Pmax':float(Pmax),'up':float(up),'lo':float(lo)}, open('result_tmp.json','w'))
