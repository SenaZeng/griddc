code = r'''
"""T05: max data-center load at bus 2 with DC power flow, rule-A dispatch, N-1 security."""
import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json

net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
lim  = pd.read_csv('limits.csv')
h    = float(pd.read_csv('load_profile.csv').h.iloc[0])
BUS_DC = 2

loads = net0.load[['bus','p_mw']].copy()
loads['p_mw'] = loads.p_mw * h
Ltot  = loads.p_mw.sum()
pmax  = gens.p_max_mw.values
Ptot  = pmax.sum()
nbus  = len(net0.bus)

branches = lim.branch_id.tolist()
def ends(bid):
    i = int(bid.split('_')[1])
    if bid.startswith('line'):
        r = net0.line.loc[i]; return int(r.from_bus), int(r.to_bus)
    r = net0.trafo.loc[i]; return int(r.hv_bus), int(r.lv_bus)

def build(Pdc, outage=None):
    n = pp.from_json('network.json')
    n.gen = n.gen.iloc[0:0]; n.sgen = n.sgen.iloc[0:0]
    p = pmax * (Ltot + Pdc) / Pt                 # rule A
    agg = {}
    for g, b in zip(p, gens.bus): agg[int(b)] = agg.get(int(b), 0.0) + float(g)
    for b, v in agg.items(): pp.create_sgen(n, b, p_mw=v)
    n.load.loc[n.load.bus == BUS_DC, 'p_mw'] += Pdc
    if outage is not None:
        kind, i = outage.split('_'); i = int(i)
        (n.line if kind == 'line' else n.trafo).loc[i, 'in_service'] = False
    return n

def flows(Pdc, outage=None):
    n = build(Pdc, outage); pp.rundcpp(n); out = {}
    for r in lim.itertuples():
        if r.branch_id == outage: continue
        i = int(r.branch_id.split('_')[1])
        out[r.branch_id] = (float(n.res_line.p_from_mw.iloc[i]) if r.branch_id.startswith('line')
                            else float(n.res_trafo.p_hv_mw.iloc[i]))
    return out

def islanded(outage):
    G = nx.Graph(); G.add_nodes_from(range(nbus))
    for b in branches:
        if b != outage: G.add_edge(*ends(b))
    return not nx.is_connected(G)

topos = [None] + [b for b in branches if not islanded(b)]

# flows are affine in Pdc -> two evaluations give slope
P1, P2 = 0.0, 100.0
base = {k: (flows(P1, k), flows(P2, k)) for k in topos}

def limit(b, k):
    r = lim[lim.branch_id == b].iloc[0]
    return r.normal_mw if k is None else r.emergency_mw

Pmax = Pt - Ltot                                  # generation cap
for k in topos:
    fa, fb = base[k]
    for b in fa:
        c = fb[b] - fa[b]; L = limit(b, k)
        if c > 1e-12:   Pmax = min(Pmax, ( L - fa[b])/c)
        elif c < -1e-12: Pmax = min(Pmax, (-L - fa[b])/c)

hits = []
for k in topos:
    fa, fb = base[k]
    for b in fa:
        f = fa[b] + (fb[b]-fa[b])*Pmax
        if abs(f) >= 0.999*limit(b, k) - 1e-9:
            hits.append({"branch": b, "outage": k})

ans = {"constraints": hits}
if (Ltot + Pmax)/Pt >= 0.999:
    ans["constraints"].append({"branch": "generation_adequacy", "outage": None})
json.dump(ans, open('answer.json','w'), indent=1)
print('Pdc_max =', Pmax, 'gen ratio', (Ltot+Pmax)/Pt)
print(json.dumps(ans))
'''
open('solve.py','w').write(code)
import subprocess
print(subprocess.run(['python','solve.py'],capture_output=True,text=True).stdout)
print(open('answer.json').read())