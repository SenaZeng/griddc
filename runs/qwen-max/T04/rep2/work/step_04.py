code = '''
import pandapower as pp
import numpy as np, pandas as pd, json, networkx as nx
from scipy.sparse import csr_matrix, vstack, eye, hstack
from scipy.sparse.linalg import splu
from scipy.optimize import linprog
from pandapower.pypower.makeBdc import makeBdc

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
h = float(pd.read_csv('load_profile.csv').iloc[0]['h'])
task = json.load(open('task.json'))
dcbus = task['bus']

# background load per bus
nb = len(net.bus)
busidx = list(net.bus.index)
bpos = {b:i for i,b in enumerate(busidx)}
load = np.zeros(nb)
for _, r in net.load.iterrows():
    if r.in_service:
        load[bpos[r.bus]] += h * r.p_mw

# build DC model matrices via pandapower internals
pp.rundcpp(net)
ppc = net['_ppc']
Bbus, Bf, Pbusinj, Pfinj = makeBdc(ppc['baseMVA'], ppc['bus'], ppc['branch'])
assert np.max(np.abs(Pbusinj)) < 1e-9 and np.max(np.abs(Pfinj)) < 1e-9, 'phase shift present'

# map branch ids to ppc branch rows
lk = net._pd2ppc_lookups['branch']
def ppc_row(bid):
    kind, k = bid.split('_'); k = int(k)
    tab = net.line if kind=='line' else net.trafo
    pos = tab.index.get_loc(k)
    return lk[kind][0] + pos

brows = [ppc_row(b) for b in limits.branch_id]
Bf_b = Bf[brows, :]
nbr = len(brows)

# PTDF (slack arbitrary; injections balanced)
slack = 0
ns = [i for i in range(nb) if i != slack]
Bred = Bbus[ns,:][:,ns].tocsc()
lu = splu(Bred)
A = np.zeros((nbr, nb))
Bfd = Bf_b.toarray()
for j in range(nb):
    if j == slack: continue
    e = np.zeros(nb-1); e[ns.index(j)] = 1.0
    th = lu.solve(e)
    A[:, j] = Bfd[:, ns] @ th
H = A  # flow = H @ p

# branch endpoints in bus positions
fb = np.array([bpos[f] for f in limits.from_bus])
tb = np.array([bpos[t] for t in limits.to_bus])

# connectivity graph
G = nx.Graph()
G.add_nodes_from(range(nb))
for i in range(nbr):
    G.add_edge(fb[i], tb[i], idx=i)

normal = limits.normal_mw.to_numpy()
emerg = limits.emergency_mw.to_numpy()

# gen connection matrix
ng = len(gens)
Gm = np.zeros((nb, ng))
for j, r in gens.iterrows():
    Gm[bpos[r.bus], j] = 1.0
pmax = gens.p_max_mw.to_numpy()
e1 = np.zeros(nb); e1[bpos[dcbus]] = 1.0

HG = H @ Gm
Hd = H @ e1
HL = H @ load

# LP: x = [g(ng), Pdc]
nv = ng + 1
c = np.zeros(nv); c[-1] = -1.0
Aeq = np.zeros((1, nv)); Aeq[0,:ng] = 1.0; Aeq[0,-1] = -1.0
beq = np.array([load.sum()])

rows = []; rhs = []
# base case
M = np.hstack([HG, -Hd[:,None]])
rows.append(M); rhs.append(normal + HL)
rows.append(-M); rhs.append(normal - HL)

skipped = []
for cidx in range(nbr):
    Gc = G.copy(); Gc.remove_edge(fb[cidx], tb[cidx], )
    # remove specific edge (multi edges not in Graph; parallel lines share endpoints!)
    # need MultiGraph handling
for cidx in []:
    pass

# use MultiGraph for connectivity to handle parallel lines
MG = nx.MultiGraph()
MG.add_nodes_from(range(nb))
for i in range(nbr):
    MG.add_edge(fb[i], tb[i], key=i)

lodf_num = H[:, fb] - H[:, tb]  # H[l, from_c]-H[l,to_c] for each contingency c (column)
for cidx in range(nbr):
    MGc = MG.copy(); MGc.remove_edge(fb[cidx], tb[cidx], key=cidx)
    if not nx.is_connected(MGc):
        skipped.append(limits.branch_id[cidx]); continue
    denom = 1.0 - lodf_num[cidx, cidx]
    if abs(denom) < 1e-9:
        skipped.append(limits.branch_id[cidx]); continue
    lodf = lodf_num[:, cidx] / denom  # for each monitored line l
    for l in range(nbr):
        if l == cidx: continue
        rowH = H[l,:] + lodf[l]*H[cidx,:]
        row = np.concatenate([rowH @ Gm, [-rowH @ e1]])
        b0 = rowH @ load
        rows.append(row[None,:]); rhs.append(np.array([emerg[l] + b0]))
        rows.append(-row[None,:]); rhs.append(np.array([emerg[l] - b0]))

Aub = np.vstack(rows); bub = np.concatenate(rhs)
bounds = [(0, p) for p in pmax] + [(0, None)]
res = linprog(c, A_ub=Aub, b_ub=bub, A_eq=Aeq, b_eq=beq, bounds=bounds, method='highs')
print(res.status, res.message)
print('max Pdc =', -res.fun)
dispatch = {gens.gen_id[j]: float(res.x[j]) for j in range(ng)}
print(dispatch)
print('sum g =', sum(dispatch.values()), ' load =', load.sum())
print('skipped contingencies:', skipped)
json.dump({'value': float(-res.fun), 'dispatch': dispatch}, open('answer.json','w'), indent=1)
'''
open('solve.py','w').write(code)
exec(code)