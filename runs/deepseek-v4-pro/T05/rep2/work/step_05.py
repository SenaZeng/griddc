import pandapower as pp, pandas as pd, numpy as np, copy, warnings, networkx as nx
warnings.filterwarnings('ignore')
net=pp.from_json('network.json')
# deactivate original injection
for tbl in ['gen','sgen','ext_grid']:
    if len(net[tbl])>0:
        net[tbl]['in_service']=False
# add slack at bus 0
pp.create_ext_grid(net, 0, vm_pu=1.0, name='slack')
# add DC load bus 2
pp.create_load(net, 2, p_mw=0.0, q_mvar=0.0, name='dc')
# add gens from csv
gdf=pd.read_csv('generators.csv')
for _, row in gdf.iterrows():
    pp.create_gen(net, int(row.bus), p_mw=0.0, vm_pu=1.0, name=str(row.gen_id), max_p_mw=float(row.p_max_mw), min_p_mw=0.0)
print('buses', len(net.bus), 'loads', len(net.load), 'gens', len(net.gen), 'ext', len(net.ext_grid))
# set loads h=1
# original load scaling is 1, dc load 0. set gen outputs for D=0
P_L=net.load.loc[net.load.name!='dc','p_mw'].sum() if 'dc' in net.load.name.values else net.load.p_mw.sum()
print('P_L', P_L)
Ptot=gdf.p_max_mw.sum()
D=0.0
alpha=(P_L+D)/Ptot
# map units to bus total pmax
bus_g = gdf.groupby('bus')['p_max_mw'].sum()
for idx,row in net.gen.iterrows():
    # row.name? original gen names changed? only our gens active. set p_mw by row name matching gen_id
    if row['name'] in gdf.gen_id.values:
        pmax = float(gdf.loc[gdf.gen_id==row['name'],'p_max_mw'].iloc[0])
        net.gen.at[idx,'p_mw'] = pmax*alpha
    else:
        net.gen.at[idx,'p_mw']=0
# ensure dc load
net.load.loc[net.load.name=='dc','p_mw']=D
try:
    pp.rundcpp(net, check_connectivity=True)
    print('converged')
    print('res_line p_from first')
    print(net.res_line[['p_from_mw','p_to_mw']].head())
    print('res_trafo')
    print(net.res_trafo[['p_hv_mw','p_lv_mw']].head())
    print('res_ext_grid')
    print(net.res_ext_grid[['p_mw']])
    print('sum gen', net.res_gen.p_mw.sum(), 'sum load', net.res_load.p_mw.sum())
except Exception as e:
    print('ERROR', type(e), e)
    import traceback; traceback.print_exc()
