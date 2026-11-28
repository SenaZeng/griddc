import pandapower as pp, pandas as pd, numpy as np

net = pp.from_json('network.json')
gen_df = pd.read_csv('generators.csv')
total_max = gen_df.p_max_mw.sum()
total_load = net.load.p_mw.sum()
net.gen = net.gen.iloc[0:0]
net.sgen = net.sgen.iloc[0:0]
net.ext_grid = net.ext_grid.iloc[0:0]
net.poly_cost = net.poly_cost.iloc[0:0]
for _, r in gen_df.iterrows():
    pp.create_sgen(net, r.bus, p_mw=r.p_max_mw * total_load / total_max, q_mvar=0, name=r.gen_id, controllable=False)
# dummy slack with zero
pp.create_ext_grid(net, bus=12, vm_pu=1.0, va_degree=0, min_p_mw=0, max_p_mw=0, slack_weight=1.0, in_service=True)
pp.rundcpp(net, trafo_model='pi', check_connectivity=False, init='flat')
print('ok')
print(net.res_ext_grid[['p_mw']])
print(net.res_bus[['va_degree','p_mw']].head(15))
# check sum injections
print('total sgen', net.res_sgen.p_mw.sum(), 'total load', net.load.p_mw.sum())
