import numpy as np, pandas as pd, pandapower as pp
from scipy.optimize import linprog

net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv')
T = len(prof); hours = prof.h.values
C = gens.p_max_mw.sum()
base_load = net0.load.p_mw.sum()
print('total capacity', C, 'base load', base_load)

# map unit rows
unit_idx = {}
for _, r in gens.iterrows():
    kind, i = r.gen_id.rsplit('_', 1)
    unit_idx[r.gen_id] = (kind, int(i), r.bus, r.p_max_mw)

branch_list = []
for _, r in limits.iterrows():
    kind, i = r.branch_id.rsplit('_', 1)
    branch_list.append((kind, int(i), r.normal_mw))

def flows_for(t, p):
    net = pp.from_json('network.json')
    L = base_load * hours[t]
    total = L + p
    ratio = total / C
    # set all units
    for gid, (kind, i, bus, cap) in unit_idx.items():
        out = cap * ratio
        if kind == 'gen':
            net.gen.at[i, 'p_mw'] = out
        elif kind == 'sgen':
            net.sgen.at[i, 'p_mw'] = out
        elif kind == 'ext_grid':
            # keep ext_grid as slack with 0 residual: add sgen carrying its share
            pp.create_sgen(net, bus=bus, p_mw=out, q_mvar=0)
            net.ext_grid.at[i, 'p_mw'] = 0.0
    # scale loads
    net.load.scaling = hours[t]
    # data center
    pp.create_load(net, bus=22, p_mw=p, q_mvar=0)
    pp.rundcpp(net)
    slack = net.res_ext_grid.p_mw.values[0]
    f = []
    for kind, i, lim in branch_list:
        if kind == 'line':
            v = max(abs(net.res_line.at[i,'p_from_mw']), abs(net.res_line.at[i,'p_to_mw']))
            v = net.res_line.at[i,'p_from_mw']
        else:
            v = net.res_trafo.at[i,'p_hv_mw']
        f.append(v)
    return np.array(f), slack, ratio

A = np.zeros((T, len(branch_list))); B = np.zeros((T, len(branch_list)))
for t in range(T):
    f0, s0, r0 = flows_for(t, 0.0)
    f1, s1, r1 = flows_for(t, 1.0)
    f5, s5, r5 = flows_for(t, 5.0)
    assert abs(s0) < 1e-6 and abs(s1) < 1e-6, (s0, s1)
    assert np.max(np.abs(f5 - (f0 + 5*(f1-f0)))) < 1e-6
    A[t] = f0; B[t] = f1 - f0

lim = limits.normal_mw.values
lo = np.full(T, 0.0); hi = np.full(T, np.inf)
for t in range(T):
    for j in range(len(branch_list)):
        a, b, L = A[t,j], B[t,j], lim[j]
        if abs(b) < 1e-12:
            if abs(a) > L + 1e-9:
                hi[t] = -1; lo[t] = 1  # infeasible even at p=0
            continue
        x1 = (-L - a)/b; x2 = (L - a)/b
        l_, h_ = min(x1,x2), max(x1,x2)
        lo[t] = max(lo[t], l_); hi[t] = min(hi[t], h_)
    # capacity constraint: L_t + p <= C
    hi[t] = min(hi[t], C - base_load*hours[t])
print('hour  lo  hi')
for t in range(T):
    print(t+1, round(lo[t],4), round(hi[t],4))
np.save('A.npy', A); np.save('B.npy', B)
import json
json.dump({'lo': lo.tolist(), 'hi': hi.tolist(), 'C': float(C), 'base_load': float(base_load)}, open('intervals.json','w'))
rigid = min(hi)
print('rigid feasible?', max(lo) <= min(hi), 'rigid_value =', rigid)