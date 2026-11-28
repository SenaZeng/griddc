code = r'''
import pandapower as pp, numpy as np, pandas as pd, json, networkx as nx
net = pp.from_json('network.json')
ans = json.load(open('answer.json'))
units = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
D = ans['value']
base_load = net.load.groupby('bus')['p_mw'].sum()
P = np.zeros(len(net.bus))
for i,r in units.iterrows():
    P[int(r['bus'])] += ans['dispatch'][r['gen_id']]
for b,p in base_load.items(): P[int(b)] -= p
P[1] -= D

def flows(line_off=None, trafo_off=None):
    n = pp.from_json('network.json')
    n.load['p_mw']=0.0; n.sgen['p_mw']=0.0; n.gen['p_mw']=0.0
    for b in range(len(n.bus)):
        if abs(P[b])>1e-12: pp.create_sgen(n,b,p_mw=P[b])
    if line_off is not None: n.line.loc[line_off,'in_service']=False
    if trafo_off is not None: n.trafo.loc[trafo_off,'in_service']=False
    pp.rundcpp(n)
    f = np.concatenate([n.res_line.p_from_mw.reindex(range(len(n.line))).values,
                        n.res_trafo.p_hv_mw.reindex(range(len(n.trafo))).values])
    return f

f0 = flows()
print('normal worst ratio:', max(abs(f0)/lim.normal_mw.values))

viol=[]
for k in range(len(lim)):
    bid = lim.branch_id[k]
    kind, idx = bid.split('_'); idx=int(idx)
    G2 = nx.Graph(); G2.add_nodes_from(range(len(net.bus)))
    for j,r in lim.iterrows():
        if j==k: continue
        G2.add_edge(int(r.from_bus), int(r.to_bus))
    if not nx.is_connected(G2):
        print('skip islanding:', bid); continue
    f = flows(line_off=idx) if kind=='line' else flows(trafo_off=idx)
    f = np.delete(f, k)
    em = np.delete(lim.emergency_mw.values, k)
    r = np.abs(f)/em
    if r.max() > 1+1e-6: viol.append((bid, lim.branch_id[int(np.argmax(r))], r.max()))
    if r.max() > 0.999: print('tight', bid, lim.branch_id[int(np.argmax(r))], r.max(), f[int(np.argmax(r))], em[int(np.argmax(r))])
print('violations:', viol)
'''
open('verify2.py','w').write(code)
exec(compile(code,'verify2.py','exec'))
