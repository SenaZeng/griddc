import pandapower as pp, pandas as pd, numpy as np

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
Pbg = net.load.p_mw.sum()
S = gens.p_max_mw.sum()
alpha = Pbg/S
ext_max = gens.loc[gens.gen_id=='ext_grid_0','p_max_mw'].iloc[0]

for idx, row in gens.iterrows():
    gid = row.gen_id
    pmax = row.p_max_mw
    p = pmax*alpha
    if gid.startswith('gen_'):
        i = int(gid.rsplit('_',1)[1])
        net.gen.at[i, 'p_mw'] = p
    elif gid.startswith('sgen_'):
        i = int(gid.rsplit('_',1)[1])
        net.sgen.at[i, 'p_mw'] = p
    elif gid.startswith('ext_grid_'):
        pass
pp.rundcpp(net, check_connectivity=False, init='flat')
print('ext res', net.res_ext_grid)
print('expected ext share', ext_max*alpha)
print('res_line columns', net.res_line.columns.tolist())
print(net.res_line[['from_bus','to_bus','p_from_mw','p_to_mw','pl_mw']].head(10))
print('res_trafo columns', net.res_trafo.columns.tolist())
print(net.res_trafo[['hv_bus','lv_bus','p_hv_mw','p_lv_mw','pl_mw']].head())
print('gen sum', net.gen.p_mw.sum(), 'sgen sum', net.sgen.p_mw.sum())
