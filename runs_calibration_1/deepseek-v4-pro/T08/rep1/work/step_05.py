import pandapower as pp
import pandas as pd
import numpy as np

def build_net(h=1.0, p_dc=0.0):
    net=pp.from_json('network.json')
    gens=pd.read_csv('generators.csv')
    sum_max=gens.p_max_mw.sum()
    total_load=h*net.load.p_mw.sum() + p_dc
    # clear existing gen/sgen but keep ext_grid slack
    net.gen.drop(net.gen.index, inplace=True)
    net.sgen.drop(net.sgen.index, inplace=True)
    # add all generator units as sgen
    for _, row in gens.iterrows():
        pp.create_sgen(net, row.bus, p_mw=row.p_max_mw/sum_max*total_load, name=row.gen_id, in_service=True)
    # scale loads
    net.load['p_mw'] = net.load['p_mw'] * h
    # add datacenter load at bus22
    if p_dc != 0:
        pp.create_load(net, 22, p_mw=p_dc, name='dc')
    return net

net=build_net(1.0, 0.0)
print('total gen', net.sgen.p_mw.sum(), 'total load', net.load.p_mw.sum())
try:
    pp.rundcpp(net, trafo_model='pi')
except Exception as e:
    print('rundcpp error', e)
    raise
print('ext_grid res', net.res_ext_grid)
print('converged', net.converged)
print('line flows first')
print(net.res_line[['p_from_mw','p_to_mw','pl_mw','loading_percent']].head())
print('trafo flows')
print(net.res_trafo[['p_hv_mw','p_lv_mw','pl_mw','loading_percent']].head())
print('max line pl', net.res_line.pl_mw.abs().max(), 'max trafo pl', net.res_trafo.pl_mw.abs().max())
