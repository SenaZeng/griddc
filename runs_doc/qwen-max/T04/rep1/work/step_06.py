import pandapower as pp, numpy as np, pandas as pd, networkx as nx, json, time

net = pp.from_json('network.json')
lim = pd.read_csv('limits.csv')
gens = pd.read_csv('generators.csv')
prof = pd.read_csv('load_profile.csv')
h = float(prof.loc[prof.hour==1,'h'].iloc[0])

nbus = len(net.bus)
branches = []
for _,r in lim.iterrows():
    t,i = r.branch_id.split('_'); i=int(i)
    branches.append((t,i,r.from_bus,r.to_bus,r.normal_mw,r.emergency_mw))
nb = len(branches)

# base graph connectivity for contingencies
def connected(exclude=None):
    G = nx.Graph(); G.add_nodes_from(range(nbus))
    for t,i,f,to,_,_ in branches:
        if exclude==(t,i): continue
        tab = net.line if t=='line' else net.trafo
        if not tab.in_service.at[i]: continue
        G.add_edge(f,to)
    return nx.is_connected(G)

# prepare net: zero all generation, loads scaled
net0 = pp.from_json('network.json')
net0.load.p_mw *= h
net0.gen.p_mw = 0.0
net0.sgen.p_mw = 0.0
# test injection sgen
test_sgen = pp.create_sgen(net0, bus=0, p_mw=0.0)

def get_flows(n):
    f = np.empty(nb)
    for k,(t,i,_,_,_,_) in enumerate(branches):
        if t=='line': f[k] = n.res_line.p_from_mw.at[i]
        else: f[k] = n.res_trafo.p_hv_mw.at[i]
    return f

def build_A(exclude=None):
    n = net0
    if exclude is not None:
        t,i = exclude
        (n.line if t=='line' else n.trafo).in_service.at[i] = False
    n.load.scaling = 0.0  # remove loads for sensitivity
    A = np.zeros((nb,nbus))
    for k in range(nbus):
        n.sgen.at[test_sgen,'bus'] = k
        n.sgen.at[test_sgen,'p_mw'] = 1.0
        pp.rundcpp(n)
        A[:,k] = get_flows(n)
    n.sgen.at[test_sgen,'p_mw'] = 0.0
    n.load.scaling = 1.0
    if exclude is not None:
        t,i = exclude
        (n.line if t=='line' else n.trafo).in_service.at[i] = True
    return A

t0=time.time()
A0 = build_A()
# verify linearity with random balanced injection
rng = np.random.default_rng(0)
P = rng.normal(size=nbus); P -= P.sum()/nbus
net0.sgen.p_mw = 0.0
tmp = pp.create_sgen(net0, bus=0, p_mw=0.0)
# inject via multiple sgens: use load negative instead
net0.load.p_mw = 0.0
sg = [pp.create_sgen(net0, bus=k, p_mw=P[k]) for k in range(nbus)]
pp.rundcpp(net0)
ftrue = get_flows(net0)
print('lin check err', np.abs(A0@P - ftrue).max())
for s in sg: net0.sgen.drop(s, inplace=True) if False else None
# restore loads
net0 = pp.from_json('network.json'); net0.load.p_mw *= h
net0.gen.p_mw=0; net0.sgen.p_mw=0
test_sgen = pp.create_sgen(net0, bus=0, p_mw=0.0)

conts = []
for t,i,f,to,nm,em in branches:
    if connected((t,i)):
        Ac = build_A((t,i))
        conts.append((t,i,Ac))
    else:
        print('islanding outage excluded:', t, i)
print('n contingencies', len(conts), 'time', time.time()-t0)
np.savez('sens.npz', A0=A0, **{f'{t}_{i}':Ac for t,i,Ac in conts})
json.dump({'conts':[[t,i] for t,i,_ in conts]}, open('conts.json','w'))