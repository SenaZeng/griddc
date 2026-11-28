import shutil, json
code = r'''
"""Task T04: maximize datacenter load at bus 1 subject to DC power flow,
generator limits, and preventive N-1 security (rule B).

Method: linear sensitivity matrix (PTDF) obtained by finite differences from
pandapower.rundcpp (exact for the linearised DC model), then an LP (HiGHS).
"""
import copy, json
import numpy as np, pandas as pd, pandapower as pp, networkx as nx
from scipy.optimize import linprog

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
NB, NL, NT = len(net.bus), len(net.line), len(net.trafo)
NBR = NL + NT
branches = [('line', i) for i in net.line.index] + [('trafo', i) for i in net.trafo.index]
NG = len(gens)
norm, emer = limits.normal_mw.values, limits.emergency_mw.values


def build(skip=None):
    """Network with zero injections plus one 1-MW probe sgen per bus."""
    netc = copy.deepcopy(net)
    netc.load['p_mw'] = 0.0
    netc.gen['p_mw'] = 0.0
    netc.sgen['p_mw'] = 0.0
    if skip is not None:
        kind, idx = skip
        (netc.line if kind == 'line' else netc.trafo).at[idx, 'in_service'] = False
    for b in range(NB):
        pp.create_sgen(netc, bus=b, p_mw=0.0, q_mvar=0.0, name='probe%d' % b)
    netc.sgen.index = pd.RangeIndex(len(netc.sgen))
    probe = np.arange(len(netc.sgen) - NB, len(netc.sgen))
    return netc, probe


def get_A(skip=None):
    """A[k, b] = flow on branch k for 1 MW injected at bus b (slack at bus 12)."""
    netc, probe = build(skip)
    A = np.zeros((NBR, NB))
    for b in range(NB):
        netc.sgen.loc[probe[b], 'p_mw'] = 1.0
        pp.rundcpp(netc, numba=False)
        A[:, b] = np.concatenate([netc.res_line.p_from_mw.values,
                                  netc.res_trafo.p_hv_mw.values])
        netc.sgen.loc[probe[b], 'p_mw'] = 0.0
    return A


# ----- connectivity (which contingencies island the network -> excluded) -----
def is_connected(skip):
    G = nx.Graph()
    G.add_nodes_from(net.bus.index)
    for i, r in net.line.iterrows():
        if skip != ('line', i):
            G.add_edge(r.from_bus, r.to_bus)
    for i, r in net.trafo.iterrows():
        if skip != ('trafo', i):
            G.add_edge(r.hv_bus, r.lv_bus)
    return nx.is_connected(G)


As = {'base': get_A()}
for br in branches:
    if not is_connected(br):
        print('excluded (islanding):', br)
        continue
    As[br] = get_A(br)

Cg = np.zeros((NB, NG))
for j, r in gens.iterrows():
    Cg[r.bus, j] = 1.0
Lbus = np.bincount(net.load.bus.values, weights=net.load.p_mw.values, minlength=NB)
e1 = np.zeros(NB); e1[1] = 1.0          # datacenter sits at pandapower bus 1
n = NG + 1                               # vars: gen dispatches + datacenter power

MARGIN = 3e-5                            # small security margin on all limits


def solve(margin):
    A_ub, b_ub = [], []
    def add_case(M, lims, mask=None):
        lim = np.asarray(lims, float) - margin
        Ac, Al, Ad = M @ Cg, M @ Lbus, M @ e1
        for k in range(M.shape[0]):
            if mask is not None and not mask[k]:
                continue
            row = np.zeros(n); row[:NG] = Ac[k]; row[NG] = -Ad[k]
            A_ub.append(row); b_ub.append(lim[k] + Al[k])
            A_ub.append(-row); b_ub.append(lim[k] - Al[k])
    add_case(As['base'], norm)                      # normal state
    for br in branches:                             # preventive N-1
        if br not in As:
            continue
        mask = np.ones(NBR, bool)
        mask[branches.index(br)] = False            # outaged branch not checked
        add_case(As[br], emer, mask)
    A_eq = np.zeros((1, n)); A_eq[0, :NG] = 1.0; A_eq[0, NG] = -1.0
    return linprog(np.r_[np.zeros(NG), -1.0], A_ub=np.array(A_ub), b_ub=np.array(b_ub),
                   A_eq=A_eq, b_eq=np.array([Lbus.sum()]),
                   bounds=[(0.0, r.p_max_mw) for _, r in gens.iterrows()] + [(0.0, None)],
                   method='highs')


res = solve(0.0)
print('exact optimum (no margin): %.6f MW' % res.x[NG])
res = solve(MARGIN)
x = res.x
disp = {gid: round(float(v), 6) for gid, v in zip(gens.gen_id, x[:NG])}
dc = round(sum(disp.values()) - float(Lbus.sum()), 6)
json.dump({'value': dc, 'dispatch': disp}, open('answer.json', 'w'), indent=1)
print('datacenter power = %.6f MW' % dc)

# ---------------------------- verification with pandapower -------------------
def set_disp(netc):
    for gid in gens.gen_id:
        if gid.startswith('gen_'):
            netc.gen.at[int(gid.split('_')[1]), 'p_mw'] = disp[gid]
        elif gid.startswith('sgen_'):
            netc.sgen.at[int(gid.split('_')[1]), 'p_mw'] = disp[gid]
    netc.load.at[1, 'p_mw'] += dc
    return netc

netc = set_disp(copy.deepcopy(net))
pp.rundcpp(netc)
f = np.concatenate([netc.res_line.p_from_mw.values, netc.res_trafo.p_hv_mw.values])
print('balance error %.2e, ext_grid output %.4f' %
      (abs(sum(disp.values()) - net.load.p_mw.sum() - dc), netc.res_ext_grid.p_mw.iloc[0]))
print('normal state max ratio %.6f' % (np.abs(f) / norm).max())
worst = 0.0
for br in branches:
    if br not in As:
        continue
    netd = set_disp(copy.deepcopy(net))
    kind, idx = br
    (netd.line if kind == 'line' else netd.trafo).at[idx, 'in_service'] = False
    pp.rundcpp(netd)
    fd = np.concatenate([netd.res_line.p_from_mw.values, netd.res_trafo.p_hv_mw.values])
    m = np.ones(NBR, bool); m[branches.index(br)] = False
    worst = max(worst, (np.abs(fd) / emer)[m].max())
print('worst N-1 ratio %.6f' % worst)
'''
open('solve.py','w').write(code)
print('written')
