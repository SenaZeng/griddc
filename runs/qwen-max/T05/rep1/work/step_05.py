import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
h = float(pd.read_csv('load_profile.csv').h.iloc[0])
task = json.load(open('task.json'))
dcbus = task['bus']

for _,r in gens.iterrows():
    kind, idx = r.gen_id.rsplit('_',1); idx=int(idx)
    if kind=='gen': assert net.gen.at[idx,'bus']==r.bus
    elif kind=='sgen': assert net.sgen.at[idx,'bus']==r.bus
    else: assert net.ext_grid.at[idx,'bus']==r.bus
print("mapping ok")

base_load = np.zeros(len(net.bus))
for _,r in net.load.iterrows():
    if r.in_service: base_load[int(r.bus)] += r.p_mw * r.scaling
L = h*base_load.sum()
C = gens.p_max_mw.sum()
print("total background load", L, "total cap", C)

net.load.p_mw = net.load.p_mw * h
dc_idx = pp.create_load(net, bus=dcbus, p_mw=0.0, q_mvar=0.0)
eg_extra = pp.create_sgen(net, bus=int(net.ext_grid.at[0,'bus']), p_mw=0.0)
n_gen = len(net.gen); n_sgen_orig = 22

branches = list(limits.branch_id)
def set_dispatch(P):
    D = L + P
    for i in range(n_gen): net.gen.at[i,'p_mw'] = gens.p_max_mw[i]*D/C
    for i in range(n_sgen_orig): net.sgen.at[i,'p_mw'] = gens.p_max_mw[n_gen+i]*D/C
    net.sgen.at[eg_extra,'p_mw'] = gens.p_max_mw.iloc[-1]*D/C
    net.load.at[dc_idx,'p_mw'] = P

def flows():
    pp.rundcpp(net)
    f = {}
    for i in net.line.index: f[f'line_{i}'] = net.res_line.at[i,'p_from_mw']
    for i in net.trafo.index: f[f'trafo_{i}'] = net.res_trafo.at[i,'p_hv_mw']
    assert abs(net.res_ext_grid.p_mw.sum()) < 1e-6, net.res_ext_grid.p_mw
    return np.array([f[b] for b in branches])

def connected(outage=None):
    G = nx.Graph()
    G.add_nodes_from(net.bus.index[net.bus.in_service])
    for i,r in net.line.iterrows():
        if r.in_service and f'line_{i}'!=outage: G.add_edge(r.from_bus, r.to_bus)
    for i,r in net.trafo.iterrows():
        if r.in_service and f'trafo_{i}'!=outage: G.add_edge(r.hv_bus, r.lv_bus)
    return nx.is_connected(G)

scenarios = {}
set_dispatch(0.0); f0 = flows()
set_dispatch(1.0); f1 = flows()
scenarios[None] = (f0, f1-f0)

for b in branches:
    if not connected(b):
        print("skip outage (disconnects):", b); continue
    kind, idx = b.rsplit('_',1); idx=int(idx)
    net[kind].at[idx,'in_service']=False
    set_dispatch(0.0); f0c = flows()
    set_dispatch(1.0); f1c = flows()
    net[kind].at[idx,'in_service']=True
    scenarios[b] = (f0c, f1c-f0c)

cons = []
lim = limits.set_index('branch_id')
for outage,(a,d) in scenarios.items():
    for j,b in enumerate(branches):
        if b==outage: continue
        M = lim.at[b,'normal_mw'] if outage is None else lim.at[b,'emergency_mw']
        cons.append((b,outage,a[j],d[j],M))
Pmax = C - L
for b,o,a,d,M in cons:
    if abs(d) < 1e-12:
        if abs(a) > M + 1e-9: print("INFEASIBLE fixed", b,o,a,M)
        continue
    hi = max((M-a)/d, (-M-a)/d)
    if hi < Pmax: Pmax = hi
Pmax = max(Pmax, 0.0)
print("Pmax =", Pmax, " D =", L+Pmax, " C =", C)
for b,o,a,d,M in cons:
    v = a + d*Pmax
    if abs(v) > M + 1e-6: print("VIOLATION", b,o,v,M)

ans = []
for b,o,a,d,M in cons:
    ratio = abs(a+d*Pmax)/M
    if ratio >= 0.999:
        ans.append({"branch": b, "outage": o})
        print("binding:", b, o, ratio)
if (L+Pmax) >= 0.999*C:
    ans.append({"branch":"generation_adequacy","outage":None})
    print("gen adequacy binding", (L+Pmax)/C)
json.dump({"constraints": ans}, open('answer.json','w'), indent=1)
print(json.dumps({"constraints":ans}))
# save details for verification
import pickle
pickle.dump({'cons':cons,'Pmax':Pmax,'L':L,'C':C}, open('details.pkl','wb'))