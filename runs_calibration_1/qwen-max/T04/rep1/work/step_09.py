import numpy as np, pandas as pd, json
import pandapower as pp

gens = pd.read_csv('generators.csv'); limits = pd.read_csv('limits.csv')
x = np.load('sol.npy'); g = x[:-1]; d = x[-1]
N = limits.normal_mw.values; E = limits.emergency_mw.values
conn = np.load('conn.npy')

def build():
    net = pp.from_json('network.json')
    net.gen.loc[:,'p_mw'] = 0.0
    net.sgen.loc[:,['p_mw','q_mvar']] = 0.0
    for j, r in gens.iterrows():
        kind, idx = r.gen_id.rsplit('_', 1); idx = int(idx)
        if kind == 'gen': net.gen.at[idx,'p_mw'] = g[j]
        elif kind == 'sgen': net.sgen.at[idx,'p_mw'] = g[j]
    pp.create_load(net, bus=1, p_mw=d, q_mvar=0.0)
    return net

def flows(net):
    return np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])

net = build()
pp.rundcpp(net)
f = flows(net)
print("ext_grid p:", net.res_ext_grid.p_mw.values, "assigned:", g[-1])
print("base max violation:", np.max(np.abs(f) - N))
worst = np.argmax(np.abs(f) - N); print("worst base branch:", limits.branch_id[worst], f[worst], N[worst])

maxviol = -1e9; worstinfo=None
for k in range(len(limits)):
    if not conn[k]: continue
    netc = build()
    kind, idx = limits.branch_id[k].split('_'); idx=int(idx)
    if kind=='line': netc.line.at[idx,'in_service']=False
    else: netc.trafo.at[idx,'in_service']=False
    pp.rundcpp(netc)
    fc = flows(netc)
    mask = np.arange(len(limits)) != k
    v = np.max(np.abs(fc[mask]) - E[mask])
    if v > maxviol:
        maxviol = v
        l = int(np.argmax(np.where(mask, np.abs(fc)-E, -1e9)))
        worstinfo = (limits.branch_id[k], limits.branch_id[l], fc[l], E[l])
print("worst N-1 violation:", maxviol, worstinfo)
print("d =", d)
# gen bounds check
print("gen bounds ok:", np.all(g >= -1e-9) and np.all(g <= gens.p_max_mw.values + 1e-9))
print("balance:", g.sum(), 2853.99 + d)