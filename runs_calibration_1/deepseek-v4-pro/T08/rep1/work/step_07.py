import pandapower as pp
import pandas as pd
import numpy as np

def build_net(h=1.0, p_dc=0.0):
    net=pp.from_json('network.json')
    gens=pd.read_csv('generators.csv')
    sum_max=gens.p_max_mw.sum()
    total_load=h*net.load.p_mw.sum() + p_dc
    net.gen.drop(net.gen.index, inplace=True)
    net.sgen.drop(net.sgen.index, inplace=True)
    for _, row in gens.iterrows():
        pp.create_sgen(net, row.bus, p_mw=row.p_max_mw/sum_max*total_load, name=row.gen_id, in_service=True)
    net.load['p_mw'] = net.load['p_mw'] * h
    if p_dc != 0:
        pp.create_load(net, 22, p_mw=p_dc, name='dc')
    return net

net=build_net(1.0, 0.0)
pp.rundcpp(net)
print('ext_grid res', net.res_ext_grid)
print('line flows')
print(net.res_line[['p_from_mw','p_to_mw','pl_mw','loading_percent']].head(10))
print('trafo flows')
print(net.res_trafo[['p_hv_mw','p_lv_mw','pl_mw','loading_percent']].head())
print('max abs p_from', net.res_line.p_from_mw.abs().max(), 'max abs trafo p_hv', net.res_trafo.p_hv_mw.abs().max())
