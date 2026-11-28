import pandapower as pp, pandas as pd, numpy as np

net = pp.from_json('network.json')
# Remove all gen/sgen/ext_grid, add sgens for all generators from csv with p_mw per rule A x=0 (total load).
gen_df = pd.read_csv('generators.csv')
total_max = gen_df.p_max_mw.sum()
total_load = net.load.p_mw.sum()
print('total_max', total_max, 'total_load', total_load)
# background loads already net.load. datacenter x=0.
# disable existing elements
net.gen = net.gen.iloc[0:0]
net.sgen = net.sgen.iloc[0:0]
net.ext_grid = net.ext_grid.iloc[0:0]
net.poly_cost = net.poly_cost.iloc[0:0]
# add sgen for each generator
for _, r in gen_df.iterrows():
    pp.create_sgen(net, r.bus, p_mw=r.p_max_mw * total_load / total_max, q_mvar=0, name=r.gen_id, controllable=False)
print('sgen count', len(net.sgen))
try:
    pp.rundcpp(net, trafo_model='pi', check_connectivity=False, init='flat')
    print('ok')
    print(net.res_bus[['va_degree','p_mw']].head(12))
    print('res_sgen head', net.res_sgen[['p_mw']].head())
    print('res_ext_grid empty?', net.res_ext_grid)
except Exception as e:
    print('ERROR', type(e), e)
    import traceback; traceback.print_exc()
