import json, numpy as np, pandas as pd
code = r'''
"""T07: 数据中心最大功率 (rule A, DC power flow via pandapower.rundcpp)"""
import pandapower as pp, pandas as pd, numpy as np, json

net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
h = pd.read_csv('load_profile.csv').h.values
base_load = net0.load.p_mw.values.copy()
L0 = base_load.sum(); Pm = gens.p_max_mw.sum()
lim = limits.normal_mw.values
br_order = [f'line_{i}' for i in range(len(net0.line))] + [f'trafo_{i}' for i in range(len(net0.trafo))]
assert list(limits.branch_id) == br_order

def flows(hh, D):
    net = pp.from_json('network.json')
    net.load['p_mw'] = hh * base_load
    net.load.loc[net.load.index.max()+1] = {'name':None,'bus':6,'p_mw':D,'q_mvar':0.0,
        'const_z_p_percent':0.0,'const_z_q_percent':0.0,'const_i_p_percent':0.0,
        'const_i_q_percent':0.0,'sn_mva':np.nan,'scaling':1.0,'in_service':True,
        'type':None,'controllable':False}
    G = hh*L0 + D
    for _, r in gens.iterrows():
        n, i = r.gen_id.rsplit('_', 1)
        net[n].at[int(i), 'p_mw'] = r.p_max_mw * G / Pm   # rule A
    net.sn_mva = 100.0
    pp.rundcpp(net, trafo_model='t', check_connectivity=True)
    return np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])

# flows are affine in (h, D)
fa = flows(1.0, 0.0)
fb = flows(0.0, 1.0)
f3 = flows(0.5, 50.0)
assert np.abs(f3 - (0.5*fa + 50*fb)).max() < 1e-8

best = np.inf
for j in range(len(fa)):
    a, b, L = fa[j], fb[j], lim[j]
    for t in range(len(h)):
        v = a*h[t]
        if abs(b) < 1e-12:
            assert abs(v) <= L + 1e-9
            continue
        d1, d2 = (L-v)/b, (-L-v)/b
        best = min(best, max(d1, d2))   # upper limit on D
print('Dmax =', best)
json.dump({'value': round(float(best), 4)}, open('answer.json', 'w'))
'''
open('solve.py','w').write(code)
print(json.load(open('answer.json')))
