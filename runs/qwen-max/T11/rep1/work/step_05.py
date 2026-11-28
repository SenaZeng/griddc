import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json, time

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv')
h = prof['h'].values
T = len(h); P = 158.4; DCBUS = 6

nb = len(net.bus)
load_bus = np.zeros(nb)
for _, row in net.load.iterrows():
    if row.in_service:
        load_bus[int(row.bus)] += row.p_mw * row.scaling
Lsum = load_bus.sum()
G = np.zeros(nb)
for _, row in gens.iterrows():
    G[int(row.bus)] += row.p_max_mw
Gtot = G.sum()

u_vec = G/Gtot*Lsum - load_bus
v_vec = G/Gtot - np.eye(nb)[DCBUS]

branches = []
for bid in lim.branch_id:
    typ, idx = bid.split('_'); idx = int(idx)
    branches.append((typ, idx))

def get_flows(n):
    f = np.zeros(len(branches))
    for k,(typ,idx) in enumerate(branches):
        if typ=='line':
            f[k] = n.res_line.at[idx,'p_from_mw']
        else:
            f[k] = n.res_trafo.at[idx,'p_hv_mw']
    return f

net0 = pp.from_json('network.json')
net0.gen['p_mw'] = 0.0
net0.sgen['p_mw'] = 0.0
net0.load = net0.load.iloc[0:0]
for b in range(nb):
    pp.create_load(net0, bus=b, p_mw=0.0)

def run_pattern(vec):
    net0.load['p_mw'] = -vec
    pp.rundcpp(net0)
    return get_flows(net0)

def connected(out_k):
    g = nx.Graph()
    g.add_nodes_from(range(nb))
    for k,(typ,idx) in enumerate(branches):
        if k==out_k: continue
        if typ=='line':
            r = net.line.loc[idx]
            if not r.in_service: continue
            g.add_edge(int(r.from_bus), int(r.to_bus))
        else:
            r = net.trafo.loc[idx]
            if not r.in_service: continue
            g.add_edge(int(r.hv_bus), int(r.lv_bus))
    return nx.is_connected(g)

t0=time.time()
cases = []
u0 = run_pattern(u_vec); v0 = run_pattern(v_vec)
cases.append(('base', u0, v0, lim.normal_mw.values, np.ones(len(branches),bool)))
skipped=[]
for k,(typ,idx) in enumerate(branches):
    if not connected(k):
        skipped.append(lim.branch_id[k]); continue
    if typ=='line': net0.line.at[idx,'in_service']=False
    else: net0.trafo.at[idx,'in_service']=False
    uc = run_pattern(u_vec); vc = run_pattern(v_vec)
    if typ=='line': net0.line.at[idx,'in_service']=True
    else: net0.trafo.at[idx,'in_service']=True
    mask = np.ones(len(branches),bool); mask[k]=False
    cases.append((lim.branch_id[k], uc, vc, lim.emergency_mw.values, mask))
print('cases', len(cases), 'skipped', skipped, 'time', time.time()-t0)

lo = np.full(T, P*(1-0.3)); hi = np.full(T, P*(1+0.15))
lo = np.maximum(lo, 0.0)
infeas_const = []
for name, uc, vc, L, mask in cases:
    a = np.outer(h, uc)
    for k in range(len(branches)):
        if not mask[k]: continue
        vv = vc[k]; limk = L[k]
        if abs(vv) < 1e-9:
            bad = np.where(np.abs(a[:,k]) > limk + 1e-7)[0]
            if len(bad): infeas_const.append((name, lim.branch_id[k], bad.tolist()))
            continue
        b1 = ( limk - a[:,k])/vv
        b2 = (-limk - a[:,k])/vv
        lo = np.maximum(lo, np.minimum(b1,b2)); hi = np.minimum(hi, np.maximum(b1,b2))
print('constant infeasible count', len(infeas_const), infeas_const[:3])
bad = np.where(lo > hi + 1e-9)[0]
print('hours with empty interval:', bad.tolist())
np.savez('coef.npz', h=h, lo=lo, hi=hi,
         cases_u=np.array([c[1] for c in cases]), cases_v=np.array([c[2] for c in cases]),
         cases_L=np.array([c[3] for c in cases]), cases_mask=np.array([c[4] for c in cases]),
         load_bus=load_bus, G=G)
print('lo range', lo.min(), lo.max(), 'hi range', hi.min(), hi.max())
print('hours hi<P:', np.where(hi < P-1e-6)[0].tolist())
print('hours lo>P:', np.where(lo > P+1e-6)[0].tolist())