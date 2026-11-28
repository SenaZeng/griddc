src = '''"""T07: max constant data-center load at bus 6 (DC power flow, rule A dispatch)."""
import pandapower as pp, pandas as pd, numpy as np, json

def build_base():
    return pp.from_json('network.json')

def solve_case(net0, gens, hval, Pd):
    net = net0.deepcopy()
    net.load['p_mw'] = net0.load.p_mw * hval
    idx = net.load.index[net.load.bus == 6]
    net.load.loc[idx, 'p_mw'] = net.load.loc[idx, 'p_mw'] + Pd
    tot = net.load.p_mw.sum()
    C = gens.p_max_mw.sum()
    f = tot / C                       # rule A ratio
    for gid, pmax in zip(gens.gen_id, gens.p_max_mw):
        kind, i = gid.rsplit('_', 1); i = int(i)
        p = pmax * f
        if kind == 'gen':      net.gen.loc[i, 'p_mw'] = p
        elif kind == 'sgen':   net.sgen.loc[i, 'p_mw'] = p
        else:                  net.ext_grid.loc[i, 'p_mw'] = p
    pp.rundcpp(net)
    res = {}
    for i in net.line.index:  res['line_%d' % i] = net.res_line.loc[i, 'p_from_mw']
    for i in net.trafo.index: res['trafo_%d' % i] = net.res_trafo.loc[i, 'p_hv_mw']
    return res

net0 = build_base()
gens = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
hs = pd.read_csv('load_profile.csv')['h'].values

a = solve_case(net0, gens, 1.0, 0.0)          # flow per unit h at Pd = 0
b1 = solve_case(net0, gens, 1.0, 1.0)
b = {k: b1[k] - a[k] for k in a}              # d flow / d Pd
L = dict(zip(lim.branch_id, lim.normal_mw))

best = None
for bid in lim.branch_id:
    for ht in hs:
        base = ht * a[bid]
        for sgn in (1, -1):                   # sgn*(base + b*Pd) <= L
            if sgn * b[bid] > 1e-12:
                cand = (L[bid] - sgn * base) / (sgn * b[bid])
                if best is None or cand < best[0]: best = (cand, bid, ht, sgn)
Pd = float(best[0])
C = gens.p_max_mw.sum()
Pd = min(Pd, C - hs.max() * net0.load.p_mw.sum())   # capacity headroom
print('binding:', best)
print('answer', Pd)
json.dump({'value': round(Pd, 2)}, open('answer.json', 'w'))
'''
open('solve.py','w').write(src)
import subprocess
print(subprocess.run(['python','solve.py'],capture_output=True,text=True).stdout)
print(open('answer.json').read())
