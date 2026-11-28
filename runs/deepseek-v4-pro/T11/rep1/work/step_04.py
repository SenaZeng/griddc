import pandapower as pp
import pandas as pd, numpy as np

net=pp.from_json('network.json')
gen_df=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
load_profile=pd.read_csv('load_profile.csv')
P=158.4
print('generators rows', len(gen_df))
print(gen_df)
print('total p_max', gen_df.p_max_mw.sum())
print('total load h=1', net.load.p_mw.sum())
print('load at bus6', net.load.loc[net.load.bus==6,'p_mw'].sum())
print('num lines', len(net.line), 'num trafos', len(net.trafo))
# bus aggregation for p_max
gen_df['type'] = gen_df.gen_id.str.split('_').str[0]
print(gen_df.groupby('type').p_max_mw.sum())
# map bus p_max
bus_pmax = gen_df.groupby('bus').p_max_mw.sum()
print(bus_pmax)
print('sum bus_pmax', bus_pmax.sum())
# set net loads zero q
net.load['q_mvar']=0.0

# Build function set_scenario(h, q_datacenter)
def set_case(net, h, q):
    # background loads
    base_load = net.load.p_mw.copy()
    net.load['p_mw'] = h * base_load
    # add datacenter load at bus6: increase load at bus6 by q
    # but base_load already includes bus6 existing load. We need distinguish; better store original load.
    net.load.loc[net.load.bus==6, 'p_mw'] += q
    total_load = h * base_load.sum() + q
    total_pmax = gen_df.p_max_mw.sum()
    # set generator outputs for each row based on bus p_max? Actually each unit output = p_max_i / total_pmax * total_load.
    # Set net.gen, sgen, ext_grid based on mapping id? Easier: set by unit rows? But net.gen rows correspond to gen_0..gen_9. sgen rows to sgen_0..sgen_21, ext_grid to ext_grid_0.
    for idx,row in gen_df.iterrows():
        p = row.p_max_mw / total_pmax * total_load
        typ = row.gen_id.split('_')[0]
        j = int(row.gen_id.split('_')[1])
        if typ=='gen':
            net.gen.at[j,'p_mw'] = p
        elif typ=='sgen':
            net.sgen.at[j,'p_mw'] = p
        elif typ=='ext_grid':
            net.ext_grid.at[j,'p_mw'] = p
    return net

# But base_load changed after setting. Need maintain original load.
orig_load = net.load.p_mw.copy()
def set_case2(net, h, q):
    net.load['p_mw'] = h * orig_load.values
    mask = net.load.bus==6
    net.load.loc[mask, 'p_mw'] += q
    total_load = h * orig_load.sum() + q
    total_pmax = gen_df.p_max_mw.sum()
    # use bus p_max: generation at each bus total = bus_pmax/total_pmax*total_load.
    # For each unit row, set p.
    for idx,row in gen_df.iterrows():
        p = row.p_max_mw / total_pmax * total_load
        typ = row.gen_id.split('_')[0]
        j = int(row.gen_id.split('_')[1])
        if typ=='gen':
            net.gen.at[j,'p_mw'] = p
        elif typ=='sgen':
            net.sgen.at[j,'p_mw'] = p
        elif typ=='ext_grid':
            net.ext_grid.at[j,'p_mw'] = p
    return net

net2=set_case2(net.copy(), 1.0, 0.0)
print('sum load', net2.load.p_mw.sum())
print('sum gen', net2.gen.p_mw.sum(), 'sgen', net2.sgen.p_mw.sum(), 'ext_grid', net2.ext_grid.p_mw.sum())
pp.rundcpp(net2, trafo_model='pi', calculate_voltage_angles=True)
print(net2.res_line[['p_from_mw','p_to_mw','loading_percent']].head())
print(net2.res_trafo[['p_hv_mw','p_lv_mw','loading_percent']].head())
print('ext_grid res', net2.res_ext_grid)
# q sensitivity: h=0 q=1
net3=set_case2(net.copy(), 0.0, 1.0)
print('case sens sums', net3.load.p_mw.sum(), net3.gen.p_mw.sum()+net3.sgen.p_mw.sum()+net3.ext_grid.p_mw.sum())
pp.rundcpp(net3, trafo_model='pi', calculate_voltage_angles=True)
print(net3.res_line[['p_from_mw','p_to_mw']].head())
print(net3.res_trafo[['p_hv_mw','p_lv_mw']].head())
print('ext_grid res', net3.res_ext_grid)