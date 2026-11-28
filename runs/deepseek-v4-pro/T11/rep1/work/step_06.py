import pandapower as pp
import pandas as pd, numpy as np, copy

net=pp.from_json('network.json')
gen_df=pd.read_csv('generators.csv')
orig_load = net.load.p_mw.copy()
total_pmax = gen_df.p_max_mw.sum()

def parse_id(s):
    parts=s.split('_')
    if parts[0]=='ext':
        typ='ext_grid'; j=int(parts[2])
    else:
        typ=parts[0]; j=int(parts[1])
    return typ,j

def set_case2(net, h, q):
    net.load['p_mw'] = h * orig_load.values
    mask = net.load.bus==6
    net.load.loc[mask, 'p_mw'] += q
    total_load = h * orig_load.sum() + q
    for idx,row in gen_df.iterrows():
        p = row.p_max_mw / total_pmax * total_load
        typ,j = parse_id(row.gen_id)
        if typ=='gen':
            net.gen.at[j,'p_mw'] = p
        elif typ=='sgen':
            net.sgen.at[j,'p_mw'] = p
        elif typ=='ext_grid':
            net.ext_grid.at[j,'p_mw'] = p
    return net

net2=set_case2(copy.deepcopy(net), 1.0, 0.0)
print('sum load', net2.load.p_mw.sum())
print('sum gen', net2.gen.p_mw.sum(), 'sgen', net2.sgen.p_mw.sum(), 'ext_grid', net2.ext_grid.p_mw.sum())
pp.rundcpp(net2, trafo_model='pi', calculate_voltage_angles=True)
print(net2.res_line[['p_from_mw','p_to_mw','loading_percent']].head())
print(net2.res_trafo[['p_hv_mw','p_lv_mw','loading_percent']].head())
print('ext_grid res', net2.res_ext_grid)
# q sensitivity: h=0 q=1
net3=set_case2(copy.deepcopy(net), 0.0, 1.0)
print('case sens sums', net3.load.p_mw.sum(), net3.gen.p_mw.sum()+net3.sgen.p_mw.sum()+net3.ext_grid.p_mw.sum())
pp.rundcpp(net3, trafo_model='pi', calculate_voltage_angles=True)
print(net3.res_line[['p_from_mw','p_to_mw']].head())
print(net3.res_trafo[['p_hv_mw','p_lv_mw']].head())
print('ext_grid res', net3.res_ext_grid)