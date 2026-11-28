code = r'''
import pandapower as pp, numpy as np, pandas as pd, networkx as nx, json
from pandapower.converter.pypower import to_ppc
from pandapower.pypower.makeBdc import makeBdc
from pandapower.pypower.idx_brch import BR_STATUS, F_BUS, T_BUS
from scipy.optimize import linprog

net = pp.from_json('network.json')
ppc = to_ppc(net, mode='pf', init='flat', check_connectivity=True)
bus0, branch0 = ppc['bus'].copy(), ppc['branch'].copy()
nb = bus0.shape[0]; nl = branch0.shape[0]
ref = 12

def build_flow(branch_mat, ref=12):
    Bbus, Bf, Pbusinj, Pfinj, Cft = makeBdc(bus0, branch_mat)
    Bbus = np.asarray(Bbus.todense()); Bf = np.asarray(Bf.todense())
    nonref = [i for i in range(nb) if i != ref]
    inv = np.linalg.inv(Bbus[np.ix_(nonref, nonref)])
    A = np.zeros((Bf.shape[0], nb))
    for k, j in enumerate(nonref):
        th = np.zeros(nb); th[nonref] = inv[:, k]
        A[:, j] = Bf @ th
    const = Pfinj - Bf[:, nonref] @ inv @ Pbusinj[nonref]
    return A, const

units = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
loads = net.load[['bus','p_mw']].values
nbus = len(net.bus)
base_load = np.zeros(nbus)
for b,p in loads: base_load[int(b)] += p
h = pd.read_csv('load_profile.csv')['h'].values[0]
base_load *= h

nu = len(units)
ubus = units['bus'].values.astype(int)
pmax = units['p_max_mw'].values.astype(float)

# incidence matrix units -> bus
M = np.zeros((nbus, nu))
for i in range(nu): M[ubus[i], i] = 1.0

# bus injections = M @ Pg - base_load - D * e_1
e1 = np.zeros(nbus); e1[1] = 1.0

A0, c0 = build_flow(branch0)
# connected graph
G0 = nx.Graph()
G0.add_nodes_from(range(nb))
for k in range(nl):
    G0.add_edge(int(branch0[k, F_BUS]), int(branch0[k, T_BUS]))
print('connected0:', nx.is_connected(G0))

cases = [(None, None)]
skipped = []
for k in range(nl):
    br = branch0.copy(); br[k, BR_STATUS] = 0
    G = nx.Graph(); G.add_nodes_from(range(nb))
    active = [i for i in range(nl) if br[i, BR_STATUS] > 0]
    for i in active:
        G.add_edge(int(br[i, F_BUS]), int(br[i, T_BUS]))
    if not nx.is_connected(G):
        skipped.append(k); continue
    A, c = build_flow(br)
    cases.append((k, (A, c, active)))
print('skipped:', skipped, [lim.iloc[k]['branch_id'] for k in skipped])
print('n cases', len(cases))

# LP: vars [Pg (nu), D]
nvar = nu + 1
cobj = np.zeros(nvar); cobj[-1] = -1.0
Aeq = np.zeros((1, nvar)); Aeq[0, :nu] = 1.0; Aeq[0, -1] = -1.0
beq = np.array([base_load.sum()])
bounds = [(0, pmax[i]) for i in range(nu)] + [(0, None)]

Aubs = []; bubs = []
for (k, dat) in cases:
    if k is None:
        A, c = A0, c0
        active = list(range(nl))
        limits = lim['normal_mw'].values
    else:
        A, c, active = dat
        limits = lim['emergency_mw'].values
    # flow = A @ (M Pg - load - D e1) + c
    Coef = A @ M            # (nl x nu)
    dvec = A @ e1
    fconst = c - A @ base_load
    for row_i, br_i in enumerate(active):
        L = limits[br_i]
        # Coef[br_i,:] Pg - dvec[br_i] D + fconst[br_i] <= L
        Aubs.append(np.concatenate([Coef[br_i, :], [-dvec[br_i]]])); bubs.append(L - fconst[br_i])
        Aubs.append(np.concatenate([-Coef[br_i, :], [dvec[br_i]]])); bubs.append(L + fconst[br_i])

res = linprog(cobj, A_ub=np.array(Aubs), b_ub=np.array(bubs), A_eq=Aeq, b_eq=beq,
              bounds=bounds, method='highs')
print(res.status, res.message)
x = res.x
print('D =', x[-1], ' objective', -res.fun)
pg = x[:nu]
for i in range(nu):
    print(units.iloc[i]['gen_id'], ubus[i], pg[i], pmax[i])
np.save('sol.npy', x)
json.dump({'value': x[-1], 'dispatch': {units.iloc[i]['gen_id']: float(pg[i]) for i in range(nu)}},
          open('answer.json','w'), indent=1)
'''
open('solve.py','w').write(code)
exec(compile(code,'solve.py','exec'))
