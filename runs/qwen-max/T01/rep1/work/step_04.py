import pandapower as pp, pandas as pd, numpy as np, json

gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
h = float(pd.read_csv('load_profile.csv').iloc[0]['h'])
Pmax_total = gens.p_max_mw.sum()

def flows(Pdc):
    net = pp.from_json('network.json')
    # zero out original generation; injections solely from generators.csv
    net.gen['p_mw'] = 0.0
    net.sgen['p_mw'] = 0.0
    net.ext_grid['p_mw'] = 0.0
    net.load['p_mw'] = net.load['p_mw'] * h
    L = net.load.p_mw.sum()
    # add task units
    for _, r in gens.iterrows():
        pp.create_sgen(net, bus=int(r.bus), p_mw=r.p_max_mw*(L+Pdc)/Pmax_total, q_mvar=0.0)
    # data center load at bus 8
    pp.create_load(net, bus=8, p_mw=Pdc, q_mvar=0.0)
    pp.rundcpp(net)
    f = {}
    for _, r in limits.iterrows():
        bid = r.branch_id
        kind, idx = bid.split('_'); idx = int(idx)
        if kind == 'line':
            f[bid] = net.res_line.at[idx, 'p_from_mw']
        else:
            f[bid] = net.res_trafo.at[idx, 'p_hv_mw']
    slack = net.res_ext_grid.p_mw.sum()
    return f, slack, L

f0, s0, L = flows(0.0)
f1, s1, _ = flows(100.0)
print('L =', L, 'Pmax_total =', Pmax_total, 'slack:', s0, s1)

# f(Pdc) = f0 + k*Pdc
best = np.inf; binding = None
rows = []
for _, r in limits.iterrows():
    bid = r.branch_id
    a = f0[bid]; k = (f1[bid]-f0[bid])/100.0
    lim = r.normal_mw
    # -lim <= a + k*x <= lim, x>=0
    if abs(k) < 1e-12:
        ub = np.inf if abs(a) <= lim + 1e-9 else -np.inf
    else:
        x1 = (-lim - a)/k; x2 = (lim - a)/k
        lo, hi = min(x1,x2), max(x1,x2)
        ub = hi if lo <= 0 or True else np.inf
        # feasible x in [lo,hi] intersect [0,inf): need lo<=... upper bound hi if hi>=0
        ub = hi if hi >= 0 else -np.inf
        if lo > 0:
            ub = -np.inf  # infeasible even at small x? actually x must >= lo >0, then upper hi still valid but lower bound matters; handle later
    rows.append((bid, a, k, lim, ub))
    if ub < best:
        best = ub; binding = bid
df = pd.DataFrame(rows, columns=['branch','f0','k','limit','ub'])
print(df.to_string())
print('max Pdc =', best, 'binding:', binding)
# verify
fv, sv, _ = flows(best)
viol = [(b, fv[b], limits.set_index('branch_id').at[b,'normal_mw']) for b in fv if abs(fv[b]) > limits.set_index('branch_id').at[b,'normal_mw']+1e-6]
print('violations at best:', viol, 'slack', sv)
json.dump({'value': round(float(best), 4)}, open('answer.json','w'))
print(open('answer.json').read())