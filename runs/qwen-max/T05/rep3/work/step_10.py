code = r'''
import numpy as np, pandas as pd, pandapower as pp, networkx as nx, json
from pandapower.pypower.makeBdc import makeBdc
from pandapower.pypower.idx_brch import F_BUS, T_BUS, BR_STATUS

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
h = float(pd.read_csv('load_profile.csv').h.iloc[0])

nb = len(net.bus)
load = np.zeros(nb)
for _, r in net.load.iterrows():
    if r.in_service: load[int(r.bus)] += r.p_mw * r.scaling * h
L = load.sum()
pmax_bus = np.zeros(nb)
for _, r in gens.iterrows(): pmax_bus[int(r.bus)] += r.p_max_mw
S = pmax_bus.sum()

pp.rundcpp(net)
ppc = net._ppc
base = ppc['baseMVA']
bus_order = ppc['bus'][:,0].astype(int)
pos = {b:i for i,b in enumerate(bus_order)}
branch = ppc['branch'].copy()
for k,(idx,r) in enumerate(net.line.iterrows()):
    assert branch[k,F_BUS]==pos[int(r.from_bus)] and branch[k,T_BUS]==pos[int(r.to_bus)]
for j,(idx,r) in enumerate(net.trafo.iterrows()):
    k = len(net.line)+j
    assert branch[k,F_BUS]==pos[int(r.hv_bus)] and branch[k,T_BUS]==pos[int(r.lv_bus)]

branch_ids = [f'line_{i}' for i in net.line.index] + [f'trafo_{i}' for i in net.trafo.index]
nbrc = len(branch_ids)

def flows(inj_mw, outage=None):
    br = branch.copy()
    if outage is not None: br[outage, BR_STATUS] = 0
    Bbus, Bf, Pbusinj, Pfinj, Cft = makeBdc(ppc['bus'], br, return_csr=False)
    Bbus = Bbus.toarray(); Bf = Bf.toarray()
    ref = np.where(ppc['bus'][:,1]==3)[0][0]
    keep = [i for i in range(len(bus_order)) if i!=ref]
    P = (inj_mw/base)[keep] - Pbusinj[keep]
    theta = np.zeros(len(bus_order))
    theta[keep] = np.linalg.solve(Bbus[np.ix_(keep,keep)], P)
    return (Bf @ theta + Pfinj) * base

def connected(outage):
    g = nx.Graph(); g.add_nodes_from(range(len(bus_order)))
    for k in range(nbrc):
        if k==outage or branch[k,BR_STATUS]==0: continue
        g.add_edge(int(branch[k,F_BUS]), int(branch[k,T_BUS]))
    return nx.is_connected(g)

def rundcpp_flows(Pdc, outage=None):
    ratio = (L+Pdc)/S
    n2 = pp.from_json('network.json')
    n2.load.scaling = h
    for i in n2.gen.index: n2.gen.at[i,'p_mw']=0.0
    for i in n2.sgen.index: n2.sgen.at[i,'p_mw']=0.0
    n2.ext_grid.at[0,'p_mw']=0.0
    for _,r in gens.iterrows():
        if r.gen_id.startswith('ext_grid'): continue
        pp.create_sgen(n2, bus=int(r.bus), p_mw=r.p_max_mw*ratio)
    pp.create_load(n2, bus=2, p_mw=Pdc)
    if outage is not None:
        if outage < len(n2.line): n2.line.at[outage,'in_service']=False
        else: n2.trafo.at[outage-len(n2.line),'in_service']=False
    pp.rundcpp(n2)
    return np.r_[n2.res_line.p_from_mw.values, n2.res_trafo.p_hv_mw.values]

# validate model vs pandapower rundcpp (normal and one outage)
for out in [None, 21, 33]:
    Ptest = 100.0
    inj = pmax_bus*((L+Ptest)/S) - load - Ptest*np.eye(nb)[2]
    fm = flows(inj, out); fp = rundcpp_flows(Ptest, out)
    mask = np.ones(nbrc, bool)
    if out is not None: mask[out]=False
    print('validation outage', out, 'max diff:', np.abs(fm[mask]-fp[mask]).max())

inj0 = pmax_bus*(L/S) - load
d = pmax_bus/S; d[2] -= 1.0

scenarios = [(None, None)] + [(k, branch_ids[k]) for k in range(nbrc) if connected(k)]
print('excluded outages:', [branch_ids[k] for k in range(nbrc) if not connected(k)])

records = []
for out, name in scenarios:
    f0 = flows(inj0, out); s = flows(inj0+d, out) - f0
    for m in range(nbrc):
        if m==out: continue
        limit = lim.normal_mw.iloc[m] if out is None else lim.emergency_mw.iloc[m]
        records.append((branch_ids[m], name, f0[m], s[m], limit))

df = pd.DataFrame(records, columns=['branch','outage','f0','s','limit'])
lo, hi = 0.0, S-L   # generation adequacy: L+Pdc <= S
for _,r in df.iterrows():
    for sign in (1,-1):
        a = sign*r.s; b = sign*r.f0 - r.limit
        if a > 1e-12: hi = min(hi, -b/a)
        elif a < -1e-12: lo = max(lo, -b/a)
Pdc = hi
print('feasible interval:', lo, hi, ' Pdc_max =', Pdc)
df['f'] = df.f0 + df.s*Pdc
df['ratio'] = df.f.abs()/df.limit
df.to_csv('constraints_check.csv', index=False)
print(df.sort_values('ratio',ascending=False).head(8).to_string())

# verify binding flows with pandapower at Pdc_max
fp = rundcpp_flows(Pdc, None)
print('normal-state check at Pdc_max, max diff:', np.abs(flows(inj0+d*Pdc)-fp).max())

ans = []
sel = df[df.ratio >= 0.999]
for _,r in sel.iterrows():
    ans.append({'branch': r.branch, 'outage': r.outage if pd.notna(r.outage) else None})
if (L+Pdc)/S >= 0.999:
    ans.append({'branch':'generation_adequacy','outage':None})
json.dump({'constraints': ans}, open('answer.json','w'), indent=1)
print('answer:', ans)
'''
open('solve.py','w').write(code)
import subprocess
r = subprocess.run(['python','solve.py'], capture_output=True, text=True)
print(r.stdout); print(r.stderr)