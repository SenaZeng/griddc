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
print('sum P (should be 0):', P.sum())

def rf(contingency=None):
    n = pp.from_json('network.json')
    n.load['p_mw'] = 0.0; n.sgen['p_mw'] = 0.0; n.gen['p_mw'] = 0.0
    for b in range(len(n.bus)):
        if abs(P[b]) > 1e-12:
            pp.create_sgen(n, b, p_mw=P[b])
    if contingency is not None:
        kind, idx = contingency
        if kind=='line': n.line.loc[idx,'in_service']=False
        else: n.trafo.loc[idx,'in_service']=False
    pp.rundcpp(n)
    return np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])

# normal
fl = np.concatenate([None]*0) if False else None
n = pp.from_json('network.json')
n.load['p_mw']=0.0; n.sgen['p_mw']=0.0; n.gen['p_mw']=0.0
for b in range(len(n.bus)):
    if abs(P[b])>1e-12: pp.create_sgen(n,b,p_mw=P[b])
pp.rundcpp(n)
f0 = np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])
viol=[]
for k in range(len(lim)):
    if abs(f0[k]) > lim.normal_mw[k] + 1e-6:
        viol.append(('normal', lim.branch_id[k], f0[k], lim.normal_mw[k]))
print('normal max ratio:', max(abs(f0[k])/lim.normal_mw[k] for k in range(len(lim))))
worst = np.argmax([abs(f0[k])/lim.normal_mw[k] for k in range(len(lim))])
print('worst normal:', lim.branch_id[worst], f0[worst])

G = nx.Graph(); G.add_nodes_from(range(len(n.bus)))
for _,r in lim.iterrows(): G.add_edge(int(r.from_bus), int(r.to_bus))
print('conn', nx.is_connected(G))
for k in range(len(lim)):
    bid = lim.branch_id[k]
    if bid.startswith('line'):
        cont = ('line', int(bid.split('_')[1]))
    else:
        cont = ('trafo', int(bid.split('_')[1]))
    G2 = nx.Graph(); G2.add_nodes_from(range(len(n.bus)))
    for j,r in lim.iterrows():
        if j==k: continue
        G2.add_edge(int(r.from_bus), int(r.to_bus))
    if not nx.is_connected(G2):
        print('skip (islanding):', bid); continue
    f = rf(cont)
    assert len(f)==len(lim)-1
    idx = [j for j in range(len(lim)) if j!=k]
    for a,j in enumerate(idx):
        if abs(f[a]) > lim.emergency_mw[j] + 1e-6:
            viol.append(('n1 '+bid, lim.branch_id[j], f[a], lim.emergency_mw[j]))
print('violations:', viol)
'''
open('verify.py','w').write(code)
exec(compile(code,'verify.py','exec'))
