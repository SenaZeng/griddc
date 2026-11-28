import pandapower as pp, pandas as pd, numpy as np, json
net = pp.from_json('network.json')
gen_df = pd.read_csv('generators.csv')
Gtot = gen_df.p_max_mw.sum()
G_bus = gen_df.groupby('bus').p_max_mw.sum()
load_bus = net.load.groupby('bus').p_mw.sum()
Lh = load_bus.sum()

def scenario(h=1.0, dc=0.0):
    n = net.deepcopy()
    for idx in n.load.index:
        n.load.at[idx,'p_mw'] = n.load.at[idx,'p_mw'] * h
        n.load.at[idx,'q_mvar'] = 0.0
    for idx in n.gen.index:
        n.gen.at[idx,'p_mw'] = 0.0
        n.gen.at[idx,'vm_pu'] = 1.0
    for idx in n.sgen.index:
        n.sgen.at[idx,'p_mw'] = 0.0
        n.sgen.at[idx,'q_mvar'] = 0.0
    n.ext_grid.at[0,'vm_pu']=1.0
    total_demand = Lh*h + dc
    for bus, gmax in G_bus.items():
        pp.create_gen(n, bus, p_mw=gmax*total_demand/Gtot, max_p_mw=gmax, min_p_mw=0, vm_pu=1.0, slack=False)
    return n

def flows(n):
    pp.rundcpp(n, init='flat')
    line_f = n.res_line.p_from_mw.values.copy()
    trafo_f = n.res_trafo.p_hv_mw.values.copy()
    return line_f, trafo_f

line_a, trafo_a = flows(scenario(1.0,0.0))
line_b, trafo_b = flows(scenario(0.0,1.0))
print('line alpha', line_a)
print('line beta', line_b)
print('trafo alpha', trafo_a)
print('trafo beta', trafo_b)
np.savez('coeffs.npz', line_a=line_a, line_b=line_b, trafo_a=trafo_a, trafo_b=trafo_b)
limits = pd.read_csv('limits.csv')
line_limits = limits[limits.branch_id.str.startswith('line_')].copy()
trafo_limits = limits[limits.branch_id.str.startswith('trafo_')].copy()
line_limits['idx'] = line_limits.branch_id.str.split('_').str[1].astype(int)
trafo_limits['idx'] = trafo_limits.branch_id.str.split('_').str[1].astype(int)
line_limits = line_limits.sort_values('idx')
trafo_limits = trafo_limits.sort_values('idx')
print('line limits idx-normal', line_limits[['idx','normal_mw']].to_numpy())
print('trafo limits idx-normal', trafo_limits[['idx','normal_mw']].to_numpy())
# Check signs: res_line p_from vs limits
