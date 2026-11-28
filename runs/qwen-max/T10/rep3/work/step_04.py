import pandas as pd, numpy as np, pandapower as pp, json

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv')
h = prof['h'].values
T = len(h)
S = gens['p_max_mw'].sum()
L0 = net.load.p_mw.sum()
print('S=',S,'L0=',L0)

# map generator ids to tables
def set_dispatch(net, total):
    for _,row in gens.iterrows():
        gid = row['gen_id']; p = row['p_max_mw']*total/S
        tbl, idx = gid.rsplit('_',1); idx=int(idx)
        if tbl=='ext_grid': continue
        net[tbl].at[idx,'p_mw'] = p
        net[tbl].at[idx,'scaling'] = 1.0

# ensure all loads scaling 1
net.load['scaling']=1.0
base_load = net.load.p_mw.copy()

# DC load at bus 6
dc_idx = pp.create_load(net, bus=6, p_mw=0.0, q_mvar=0.0)

def run(hscale, dc):
    net.load['p_mw'] = base_load*hscale
    net.load.at[dc_idx,'p_mw'] = dc
    set_dispatch(net, L0*hscale + dc)
    pp.rundcpp(net)
    f = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
    eg = net.res_ext_grid.p_mw.values[0]
    return f, eg

a, eg_a = run(1.0, 0.0)
b, eg_b = run(0.0, 1.0)
print('ext_grid check:', eg_a, 197*L0/S, eg_b, 197/S)
# verify superposition
f_test, eg_t = run(0.7, 30.0)
print('superposition err:', np.max(np.abs(f_test - (0.7*a + 30*b))), eg_t - (0.7*eg_a+30*eg_b))

# branch order check vs limits.csv
ids = [f'line_{i}' for i in net.line.index] + [f'trafo_{i}' for i in net.trafo.index]
print(ids == list(lim.branch_id))
F = lim.normal_mw.values
fb = lim.from_bus.values; tb = lim.to_bus.values
for k,i in enumerate(net.line.index):
    assert fb[k]==net.line.at[i,'from_bus'] and tb[k]==net.line.at[i,'to_bus']
for k,i in enumerate(net.trafo.index):
    j=len(net.line)+k
    assert fb[j]==net.trafo.at[i,'hv_bus'] and tb[j]==net.trafo.at[i,'lv_bus']

np.save('a.npy', a); np.save('b.npy', b); np.save('F.npy', F); np.save('h.npy', h)

# rigid max P
P_rigid = np.inf
A = np.outer(h, a)   # T x nbranch
for l in range(len(F)):
    if abs(b[l])<1e-12:
        if np.max(np.abs(A[:,l]))>F[l]+1e-9: print('infeasible base line',l)
        continue
    if b[l]>0:
        ub = (F[l]-A[:,l])/b[l]
    else:
        ub = (F[l]+A[:,l])/(-b[l])
    P_rigid = min(P_rigid, ub.min())
print('rigid P =', P_rigid)

# upper bound for flexible
P_ub = np.inf
for l in range(len(F)):
    if abs(b[l])<1e-12: continue
    if b[l]>0:
        ub = (F[l]-A[:,l])/(0.7*b[l])
    else:
        ub = (F[l]+A[:,l])/(0.7*(-b[l]))
    P_ub = min(P_ub, ub.min())
print('P_ub =', P_ub)

# filter constraints
keep = []
for l in range(len(F)):
    e1 = np.abs(A[:,l] + 0.7*b[l]*P_rigid)
    e2 = np.abs(A[:,l] + 1.15*b[l]*P_ub)
    ts = np.where(np.maximum(e1,e2) > F[l] - 1e-9)[0]
    for t in ts: keep.append((l,t))
print('kept constraints:', len(keep))
import collections
print(collections.Counter([l for l,t in keep]))
json.dump({'P_rigid':float(P_rigid),'P_ub':float(P_ub),'keep':keep}, open('prep.json','w'))