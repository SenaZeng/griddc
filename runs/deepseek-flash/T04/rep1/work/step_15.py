code = r'''
import json, numpy as np, pandas as pd, pandapower as pp, networkx as nx
a = json.load(open('answer_final.json'))
units = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv')
net = pp.from_json('network.json')
disp = {k: float(v) for k,v in a['dispatch'].items()}
val = float(a['value'])
# check bounds and balance
pmax = dict(zip(units.gen_id, units.p_max_mw)); bus_of = dict(zip(units.gen_id, units.bus))
tot = 0.0
for g,v in disp.items():
    assert -1e-9 <= v <= pmax[g]+1e-9, (g, v, pmax[g])
    tot += v
load = net.load.p_mw.sum()*1.0
print('sum disp', tot, 'load+D', load+val, 'diff', tot-load-val)
P = np.zeros(len(net.bus))
for g,v in disp.items(): P[int(bus_of[g])] += v
P -= np.bincount(net.load.bus.values, weights=net.load.p_mw.values, minlength=len(net.bus))
P[1] -= val
print('net injection sum', P.sum())

def flows(lo=None, to=None):
    n = pp.from_json('network.json')
    n.load['p_mw']=0.0; n.sgen['p_mw']=0.0; n.gen['p_mw']=0.0
    for b in range(len(n.bus)):
        if abs(P[b])>1e-12: pp.create_sgen(n,b,p_mw=P[b])
    if lo is not None: n.line.loc[lo,'in_service']=False
    if to is not None: n.trafo.loc[to,'in_service']=False
    pp.rundcpp(n)
    return np.concatenate([n.res_line.p_from_mw.reindex(range(len(n.line))).values,
                           n.res_trafo.p_hv_mw.reindex(range(len(n.trafo))).values])
f0 = flows()
nr = np.abs(f0)/lim.normal_mw.values
print('normal worst:', lim.branch_id[int(nr.argmax())], nr.max(), f0[int(nr.argmax())])
bad=[]
worstc=0
for k in range(len(lim)):
    kind, idx = lim.branch_id[k].split('_'); idx=int(idx)
    G2=nx.Graph(); G2.add_nodes_from(range(len(net.bus)))
    for j,r in lim.iterrows():
        if j!=k: G2.add_edge(int(r.from_bus), int(r.to_bus))
    if not nx.is_connected(G2): print('islanding skip', lim.branch_id[k]); continue
    f = flows(lo=idx) if kind=='line' else flows(to=idx)
    f = np.delete(f,k); em = np.delete(lim.emergency_mw.values,k)
    r = np.abs(f)/em; worstc=max(worstc,r.max())
    if r.max()>1+1e-9: bad.append((lim.branch_id[k], r.max()))
print('worst contingency ratio', worstc, 'bad', bad)
json.dump({'value': val, 'dispatch': disp}, open('answer.json','w'), indent=1)
print(open('answer.json').read()[:400])
'''
open('final.py','w').write(code)
exec(compile(code,'final.py','exec'))
