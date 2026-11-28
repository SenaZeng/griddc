code = r'''
import sys; sys.path.insert(0,'.')
import numpy as np, pandas as pd, pandapower as pp, networkx as nx, json
from dcsolve import *

net, gens, lim, lp = load_case()
h = float(lp.h.iloc[0])
L0 = net.load.p_mw.sum()*h
Pm = gens.p_max_mw.sum()
net0 = pp.from_json('network.json'); set_loads(net0, h); dispatch(net0, gens, 0.0)
pp.rundcpp(net0)
m = dcmodel(net0)   # reference model with all branches in service
nbus = m['n']
# base injection vector at P=0 and unit-P change vector
inj0 = injections(net0, gens, 0.0, h=h)
delta = np.zeros(nbus)
from collections import defaultdict
g = defaultdict(float)
for tab, idx, bus, pmax in element_map(net0, gens):
    g[bus] += pmax
for b,v in g.items(): delta[b] += v/Pm
delta[1] -= 1.0
print('check inj0 sum', inj0.sum(), 'delta sum', delta.sum())

branches = [f'line_{i}' for i in range(len(net.line))] + [f'trafo_{i}' for i in range(len(net.trafo))]
norm = dict(zip(lim.branch_id, lim.normal_mw)); emer = dict(zip(lim.branch_id, lim.emergency_mw))
# verify limits order matches ppc branch order
assert list(lim.branch_id) == branches
F = m['f']; T = m['t']

def solve(sub_out=None):
    mm = dict(m)
    stat = m['stat'].copy()
    if sub_out is not None: stat[sub_out] = 0
    b = stat/np.where(m['x']==0,1e-12,m['x'])
    A = m['A']
    Bbus = A.T @ (b[:,None]*A)
    mm.update(b=b, Bbus=Bbus, stat=stat)
    return mm

def flows(mm, inj):
    P = np.asarray(inj, float)/mm['base']
    n = mm['n']; idx = [i for i in range(n) if i != 12]
    th = np.zeros(n)
    th[idx] = np.linalg.solve(mm['Bbus'][np.ix_(idx,idx)], P[idx])
    return mm['b']*(mm['A']@th)*mm['base']

def bounds(sub_out=None, limit='normal'):
    mm = solve(sub_out)
    f0 = flows(mm, inj0); f1 = flows(mm, inj0+delta)
    slope = f1-f0
    ub = Pm - L0
    lb = 0.0
    for k in range(len(f0)):
        if sub_out is not None and k == sub_out: continue
        L = norm[branches[k]] if limit=='normal' else emer[branches[k]]
        a, s = f0[k], slope[k]
        if abs(s) < 1e-12:
            if abs(a) > L + 1e-9: return None
            continue
        p1 = ( L-a)/s; p2 = (-L-a)/s
        ub = min(ub, max(p1,p2)); lb = max(lb, min(p1,p2))
    return ub, lb

conn = nx.Graph()
conn.add_edges_from(zip(F,T))
ubN, lbN = bounds(None, 'normal')
print('normal ub', ubN, 'lb', lbN)
best = ubN; binder = ('normal', None)
res = {}
for k, bid in enumerate(branches):
    g2 = nx.Graph(); 
    for j in range(len(F)):
        if j != k: g2.add_edge(F[j], T[j])
    if nx.number_connected_components(g2) > 1:
        res[bid] = 'island'; continue
    r = bounds(k, 'emergency')
    if r is None:
        res[bid] = 'infeasible-even-P0'; continue
    ub, lb = r
    res[bid] = (round(ub,3), round(lb,3))
    if ub < best: best, binder = ub, ('n1', bid)
print(json.dumps(res, indent=0))
print('BEST', best, binder, 'gen headroom', Pm-L0)
json.dump({'value': round(float(best),4), 'binder':str(binder)}, open('answer.json','w'))
print(open('answer.json').read())
'''
open('opt.py','w').write(code)
exec(compile(code,'opt.py','exec'))
