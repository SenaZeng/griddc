import pandapower as pp, numpy as np, pandas as pd, json, networkx as nx
from pandapower.pypower.makeBdc import makeBdc
from scipy.optimize import linprog
from scipy.sparse import csr_matrix

net = pp.from_json('network.json')
pp.rundcpp(net)
ppc = net._ppc
baseMVA = ppc['baseMVA']
bus = ppc['bus']; branch = ppc['branch']
nb = bus.shape[0]; nl = branch.shape[0]
ref = int(np.where(bus[:,1]==3)[0][0])
print('ref ppc bus', ref, 'net bus lookup', net._pd2ppc_lookups['bus'][:5])
print('branch lookup', net._pd2ppc_lookups['branch'])

def ptdf_of(br):
    Bbus, Bf, Pbusinj, Pfinj = makeBdc(baseMVA, bus, br)
    keep = [i for i in range(nb) if i!=ref]
    Bred = Bbus[keep,:][:,keep].toarray()
    Binv = np.linalg.inv(Bred)
    P = np.zeros((br.shape[0], nb))
    P[:,keep] = Bf[:,keep].toarray() @ Binv
    const = Pfinj - P @ Pbusinj
    return P, const

P0, c0 = ptdf_of(branch)
print('Pfinj nonzero?', np.max(np.abs(c0)))

# branch mapping: ppc branch order = lines then trafos
lkb = net._pd2ppc_lookups['branch']
line_ids = list(range(lkb['line'][0], lkb['line'][1]))
trafo_ids = list(range(lkb['trafo'][0], lkb['trafo'][1]))
branch_names = [f'line_{i}' for i in range(len(net.line))] + [f'trafo_{i}' for i in range(len(net.trafo))]
limits = pd.read_csv('limits.csv').set_index('branch_id')
limits = limits.loc[branch_names]
normal = limits['normal_mw'].values; emerg = limits['emergency_mw'].values
# verify from/to match
fbus = branch[:,0].astype(int); tbus = branch[:,1].astype(int)
buslook = net._pd2ppc_lookups['bus']
for k,name in enumerate(branch_names):
    fb = int(limits.loc[name,'from_bus']); tb = int(limits.loc[name,'to_bus'])
    assert fbus[k]==buslook[fb] and tbus[k]==buslook[tb], name
print('branch mapping OK')

# connectivity graph
G = nx.Graph()
G.add_nodes_from(range(nb))
for k in range(nl): G.add_edge(fbus[k], tbus[k], idx=k)

gens = pd.read_csv('generators.csv')
ng = len(gens)
gbus_ppc = [buslook[int(b)] for b in gens['bus']]
pmax = gens['p_max_mw'].values
h = pd.read_csv('load_profile.csv')['h'].iloc[0]
loadvec = np.zeros(nb)
for _,r in net.load.iterrows():
    loadvec[buslook[int(r['bus'])]] += h*r['p_mw']*r['scaling']
total_load = loadvec.sum()
dc_ppc = buslook[1]
print('total load', total_load, 'sum pmax', pmax.sum())

# variables x = [g (ng), d]
nv = ng+1
# equality: sum g - d = total_load
Aeq = np.zeros((1,nv)); Aeq[0,:ng]=1; Aeq[0,ng]=-1
beq = np.array([total_load])

# build injection matrix M (nb x nv): gens +, dc -
M = np.zeros((nb,nv))
for i,bb in enumerate(gbus_ppc): M[bb,i] += 1.0
M[dc_ppc,ng] -= 1.0

rows=[]; rhs=[]
def add_scenario(P, const, keep_branches, lim):
    A = P @ M              # nbr x nv
    b = const - P @ loadvec
    for j,k in enumerate(keep_branches):
        rows.append(A[j]);  rhs.append(lim[k]-b[j])
        rows.append(-A[j]); rhs.append(lim[k]+b[j])

add_scenario(P0, c0, list(range(nl)), normal)
nscen=0
for c in range(nl):
    Gc = G.copy(); Gc.remove_edge(fbus[c], tbus[c]) if False else None
    # remove specific edge (parallel lines!)
    Gc = nx.Graph(); Gc.add_nodes_from(range(nb))
    for k in range(nl):
        if k!=c: Gc.add_edge(fbus[k], tbus[k])
    if not nx.is_connected(Gc):
        print('skip disconnected contingency', branch_names[c]); continue
    br_c = np.delete(branch, c, axis=0)
    Pc, cc = ptdf_of(br_c)
    keep = [k for k in range(nl) if k!=c]
    add_scenario(Pc, cc, keep, emerg)
    nscen+=1
print('contingencies considered:', nscen)

Aub = np.array(rows); bub = np.array(rhs)
cobj = np.zeros(nv); cobj[ng] = -1
bounds = [(0,pm) for pm in pmax] + [(0,None)]
res = linprog(cobj, A_ub=Aub, b_ub=bub, A_eq=Aeq, b_eq=beq, bounds=bounds, method='highs')
print(res.status, res.message)
d = res.x[ng]
print('max DC power =', d)
dispatch = {gens['gen_id'][i]: float(res.x[i]) for i in range(ng)}
print(dispatch)
json.dump({'value': float(d), 'dispatch': dispatch}, open('answer_draft.json','w'), indent=1)
np.save('sol_x.npy', res.x)