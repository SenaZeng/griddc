code = '''
import pandapower as pp
import numpy as np, pandas as pd, json

gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv')
h = float(prof.loc[prof.hour==1,'h'].iloc[0])

S = gens.p_max_mw.sum()

def flows_at(D):
    net = pp.from_json('network.json')
    # background loads scaled by h
    net.load.p_mw = net.load.p_mw * h
    L = net.load.p_mw.sum()
    total = L + D
    # rule A dispatch for every unit in generators.csv
    for _, g in gens.iterrows():
        gid = g.gen_id; p = g.p_max_mw * total / S
        if gid.startswith('sgen_'):
            net.sgen.at[int(gid.split('_')[1]), 'p_mw'] = p
        elif gid.startswith('ext_grid_'):
            pass  # slack: balance forces its rule-A share automatically
        else:
            net.gen.at[int(gid.split('_')[1]), 'p_mw'] = p
    # data center load at bus 8
    pp.create_load(net, bus=8, p_mw=D, q_mvar=0.0)
    pp.rundcpp(net)
    f = []
    for _, b in limits.iterrows():
        bid = b.branch_id
        if bid.startswith('line_'):
            i = int(bid.split('_')[1])
            f.append(net.res_line.at[i,'p_from_mw'])
        else:
            i = int(bid.split('_')[1])
            f.append(net.res_trafo.at[i,'p_hv_mw'])
    # check slack ext_grid got its rule-A share
    eg = net.res_ext_grid.p_mw.iloc[0]
    eg_share = gens.loc[gens.gen_id=='ext_grid_0','p_max_mw'].iloc[0]*total/S
    assert abs(eg-eg_share) < 1e-6, (eg, eg_share)
    return np.array(f), L

f0, L = flows_at(0.0)
f1, _ = flows_at(100.0)
a = f0
b = (f1-f0)/100.0
lim = limits.normal_mw.values

# feasible D: D>=0, L+D<=S (unit caps under rule A), |a+b*D|<=lim
lo, hi = 0.0, S - L
binding = None
for i in range(len(lim)):
    ai, bi, li = a[i], b[i], lim[i]
    if abs(bi) < 1e-12:
        assert abs(ai) <= li + 1e-9, ('infeasible base', limits.branch_id[i])
        continue
    # -li <= ai+bi*D <= li
    t1 = (-li-ai)/bi; t2 = (li-ai)/bi
    l_i, h_i = min(t1,t2), max(t1,t2)
    if h_i < hi:
        hi = h_i; binding = limits.branch_id[i]
    lo = max(lo, l_i)
print('L =', L, 'S =', S, 'S-L =', S-L)
Dmax = hi
print('binding branch:', binding, 'Dmax =', Dmax)
assert lo <= hi + 1e-9

# verify at Dmax
fv, _ = flows_at(Dmax)
viol = np.abs(fv) - lim
print('max violation at Dmax:', viol.max(), limits.branch_id[np.argmax(viol)])
print('flow/limit at binding:', fv[limits.branch_id==binding], lim[limits.branch_id==binding])
# check just above
fv2, _ = flows_at(Dmax+0.01)
print('max violation at Dmax+0.01:', (np.abs(fv2)-lim).max())

json.dump({'value': round(float(Dmax), 6)}, open('answer.json','w'))
print(open('answer.json').read())
'''
open('solve.py','w').write(code)
import subprocess
r = subprocess.run(['python','solve.py'], capture_output=True, text=True)
print(r.stdout); print(r.stderr)