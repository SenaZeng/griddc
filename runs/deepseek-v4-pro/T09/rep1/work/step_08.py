import pandapower as pp, pandas as pd, numpy as np
net = pp.from_json('network.json')
gen_df = pd.read_csv('generators.csv')
Gtot = gen_df.p_max_mw.sum()
G_bus = gen_df.groupby('bus').p_max_mw.sum()
load_bus = net.load.groupby('bus').p_mw.sum()
Lh = load_bus.sum()
lp = np.load('lp_result.npz')
P = float(lp['P']); d = lp['d']; r = lp['r']
h = pd.read_csv('load_profile.csv').h.values.astype(float)
T=len(h)

def build_scenario(t):
    n = net.deepcopy()
    ht=h[t]
    dc=P - d[t] + r[t]
    for idx in n.load.index:
        n.load.at[idx,'p_mw'] = n.load.at[idx,'p_mw'] * ht
        n.load.at[idx,'q_mvar'] = 0.0
    for idx in n.gen.index:
        n.gen.at[idx,'p_mw'] = 0.0
        n.gen.at[idx,'vm_pu'] = 1.0
    for idx in n.sgen.index:
        n.sgen.at[idx,'p_mw'] = 0.0
        n.sgen.at[idx,'q_mvar'] = 0.0
    n.ext_grid.at[0,'vm_pu']=1.0
    total_demand = Lh*ht + dc
    for bus, gmax in G_bus.items():
        pp.create_gen(n, bus, p_mw=gmax*total_demand/Gtot, max_p_mw=gmax, min_p_mw=0, vm_pu=1.0, slack=False)
    return n

limits_df = pd.read_csv('limits.csv')
line_lim = limits_df[limits_df.branch_id.str.startswith('line_')].copy()
trafo_lim = limits_df[limits_df.branch_id.str.startswith('trafo_')].copy()
line_lim['idx'] = line_lim.branch_id.str.split('_').str[1].astype(int)
trafo_lim['idx'] = trafo_lim.branch_id.str.split('_').str[1].astype(int)
line_lim = line_lim.sort_values('idx'); trafo_lim = trafo_lim.sort_values('idx')
F_line = line_lim.normal_mw.values; F_trafo = trafo_lim.normal_mw.values

max_line_over=0; max_trafo_over=0; worst=None
for t in range(T):
    n=build_scenario(t)
    pp.rundcpp(n, init='flat')
    lf=n.res_line.p_from_mw.values
    tf=n.res_trafo.p_hv_mw.values
    lo = np.max(np.abs(lf)-F_line) if len(lf) else 0
    to = np.max(np.abs(tf)-F_trafo) if len(tf) else 0
    if lo>max_line_over: max_line_over=lo; worst=(t,'line',np.argmax(np.abs(lf)-F_line),lo)
    if to>max_trafo_over: max_trafo_over=to; worst=(t,'trafo',np.argmax(np.abs(tf)-F_trafo),to)
print('max line over', max_line_over, 'max trafo over', max_trafo_over, 'worst', worst)
# also verify all flows match coefficients from before within tolerance
data=np.load('coeffs.npz')
alpha=np.concatenate([data['line_a'],data['trafo_a']]); beta=np.concatenate([data['line_b'],data['trafo_b']])
F=np.concatenate([F_line,F_trafo])
# compute max absolute using coefficients
maxcoef=0
for t in range(T):
    x=P-d[t]+r[t]
    fl=alpha*h[t]+beta*x
    maxcoef=max(maxcoef, np.max(np.abs(fl)-F))
print('max coef over', maxcoef)
