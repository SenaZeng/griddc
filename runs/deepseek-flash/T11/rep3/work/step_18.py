import pandapower as pp, numpy as np, pandas as pd, time, json
P=158.4; T=168
gen_csv = pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv')
lp = pd.read_csv('load_profile.csv'); h=lp.h.values
sol=np.load('lp_sol.npz'); dv=np.round(sol['d'],6); rv=np.round(sol['r'],6)
# recompute x from rounded values
x = P - dv + rv
base = pp.from_json('network.json')
pmax_gen = gen_csv[gen_csv.gen_id.str.startswith('gen_')].p_max_mw.values
pmax_sgen = gen_csv[gen_csv.gen_id.str.startswith('sgen_')].p_max_mw.values
PT = gen_csv.p_max_mw.sum(); H = base.load.p_mw.sum()
bg_loads = base.load.p_mw.values.copy()

def setup(net, t, xval):
    L = h[t]*H + xval
    net.gen['p_mw'] = pmax_gen*L/PT
    net.sgen['p_mw'] = pmax_sgen*L/PT
    net.load['p_mw'] = bg_loads*h[t]
    net.load.loc[net.load.index[6],'p_mw'] = bg_loads[6]*h[t] + xval  # load idx 6 is bus 6
    return L

t0=time.time()
net = pp.from_json('network.json')
assert net.load.bus.values[6]==6
viol=[]; maxext=0
for t in range(T):
    L = setup(net,t,x[t])
    pp.rundcpp(net)
    fl = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
    maxext=max(maxext, abs(net.res_ext_grid.p_mw.values[0] - 197.0*L/PT))
    v = np.abs(fl) - lim.normal_mw.values
    if v.max()>1e-6: viol.append((t,'normal',int(v.argmax()),v.max()))
print('normal done', time.time()-t0, 'violations', viol[:5], len(viol), 'ext grid err', maxext)
np.save('/tmp/dummy.npy', np.array([0]))
