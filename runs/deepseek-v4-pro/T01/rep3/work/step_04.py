import pandapower as pp, pandas as pd, numpy as np

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
print('total max', gens.p_max_mw.sum())
print('bg load', net.load.p_mw.sum())
print('slack share max?', gens.p_max_mw.sum() - gens[gens.gen_id=='ext_grid_0'].p_max_mw.iloc[0])
print('limits rows', len(limits))
print(limits.head())
print(net.ext_grid)
# set all non-slack gen/sgen to shares for P=0
Pbg = net.load.p_mw.sum()
S = gens.p_max_mw.sum()
alpha = Pbg/S
ext_max = gens[gens.gen_id=='ext_grid_0'].p_max_mw.iloc[0]
# Map gens
for idx, row in gens.iterrows():
    gid = row.gen_id
    pmax = row.p_max_mw
    p = pmax*alpha
    if gid.startswith('gen_'):
        i = int(gid.split('_')[1])
        net.gen.at[i, 'p_mw'] = p
    elif gid.startswith('sgen_'):
        i = int(gid.split('_')[1])
        net.sgen.at[i, 'p_mw'] = p
    elif gid.startswith('ext_grid_'):
        # leave slack; but maybe set min/max
        i = int(gid.split('_')[1])
        # net.ext_grid.at[i,'max_p_mw']=pmax? not needed
        pass
# DC load no q. run
pp.rundcpp(net, check_connectivity=False, init='flat')
print('res_line columns', net.res_line.columns.tolist())
print(net.res_line[['from_bus','to_bus','p_from_mw','p_to_mw','pl_mw','loading_percent']].head(10))
print('res_trafo columns', net.res_trafo.columns.tolist())
print(net.res_trafo[['hv_bus','lv_bus','p_hv_mw','p_lv_mw','pl_mw','loading_percent']].head())
print('ext res', net.res_ext_grid)
print('total gen p specified?')
print('gen sum', net.gen.p_mw.sum(), 'sgen sum', net.sgen.p_mw.sum())
print('slack share expected', ext_max*alpha)
