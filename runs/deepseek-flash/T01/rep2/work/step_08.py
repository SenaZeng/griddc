src = '''"""T01: max data-center load at bus 8 under DC power flow, rule A dispatch."""
import pandapower as pp, pandas as pd, numpy as np, json

net0 = pp.from_json('network.json')
h = 1.0
gens = pd.read_csv('generators.csv')      # all units (gen_*, sgen_*, ext_grid_0)
limits = pd.read_csv('limits.csv')        # branch limits
Pmax_sum = gens.p_max_mw.sum()
L = h * net0.load.p_mw.sum()              # background load at h=1
idx8 = net0.load.index[net0.load.bus == 8][0]

def solve(x):
    """DC power flow for data-center power x (rule A dispatch, bus 8 load +x)."""
    net = pp.from_json('network.json')
    net.load['p_mw'] = h * net.load.p_mw.values
    net.load.at[idx8, 'p_mw'] += x
    fac = (L + x) / Pmax_sum
    for _, r in gens.iterrows():
        gid, p = r.gen_id, r.p_max_mw * fac
        if gid.startswith('gen_'):
            net.gen.at[int(gid.split('_')[1]), 'p_mw'] = p
        elif gid.startswith('sgen_'):
            net.sgen.at[int(gid.split('_')[1]), 'p_mw'] = p
    pp.rundcpp(net, check_connectivity=False)   # ext_grid_0 -> rule-A value automatically
    fl = {f'line_{i}': net.res_line.p_from_mw.values[i] for i in range(len(net.line))}
    fl.update({f'trafo_{i}': net.res_trafo.p_hv_mw.values[i] for i in range(len(net.trafo))})
    return fl

f0, f1 = solve(0.0), solve(1.0)       # flows are affine in x
lo, hi = 0.0, np.inf
for _, r in limits.iterrows():
    a, d, lim = f0[r.branch_id], f1[r.branch_id] - f0[r.branch_id], r.normal_mw
    if abs(d) < 1e-12:
        continue
    x1, x2 = (-lim - a)/d, (lim - a)/d
    lo, hi = max(lo, min(x1, x2)), min(hi, max(x1, x2))
print('feasible x in [%.6f, %.6f]' % (lo, hi))
json.dump({'value': round(hi, 2)}, open('answer.json', 'w'))
print(open('answer.json').read())
'''
open('solve.py','w').write(src)
print(subprocess_out := __import__('subprocess').run(['python','solve.py'],capture_output=True,text=True).stdout)
print(open('answer.json').read())
