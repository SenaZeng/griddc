import pandapower as pp
import pandas as pd
import numpy as np
import copy
from pathlib import Path
net=pp.from_json('network.json')
print('ext_grid cols', net.ext_grid.columns.tolist())
print('bus', net.bus.index.tolist())
print('line res columns?')
# create test: all p zero, add sgen at bus8 1, load at bus12 1
net2=copy.deepcopy(net)
net2.load['p_mw']=0
net2.sgen['p_mw']=0
net2.gen['p_mw']=0
# add sgen at bus8? net2 already has sgen indices 0..21. create new sgen
pp.create_sgen(net2, bus=8, p_mw=1.0, name='ptdf_sgen')
pp.create_load(net2, bus=12, p_mw=1.0, name='ptdf_load')
try:
    pp.rundcpp(net2, trafo_model='pi', init='flat')
    print('converged', net2.converged)
    print(net2.res_bus[['vm_pu','va_degree','p_mw']].head())
    print('res_ext_grid')
    print(net2.res_ext_grid)
    print('res_sgen')
    print(net2.res_sgen[['p_mw']].tail())
    print('res_line')
    print(net2.res_line[['p_from_mw','p_to_mw','loading_percent']].head(38))
    print('res_trafo')
    print(net2.res_trafo[['p_hv_mw','p_lv_mw','loading_percent']].head())
except Exception as e:
    import traceback; traceback.print_exc()
