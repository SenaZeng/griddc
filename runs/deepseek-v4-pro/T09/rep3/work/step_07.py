import pandapower as pp
import numpy as np
import pandas as pd
from pandapower.pd2ppc import _pd2ppc
from pandapower.pypower.makeB import makeB
from pandapower.pypower.idx_bus import *
from pandapower.pypower.idx_brch import *

net=pp.from_json('network.json')
# set all generators per rule for some total? Use baseline no DC P=0 h=1
h=1.0
P=0.0
gen=pd.read_csv('generators.csv').set_index('gen_id')
total_cap=gen.p_max_mw.sum()
B0=net.load.p_mw.sum()
total = h*B0 + P
alpha=total/total_cap

# set gen and sgen except ext_grid to p_mw = cap*alpha, min? need set
for idx in net.gen.index:
    # matching gen_id gen_idx
    cap=gen.loc[f'gen_{idx}','p_max_mw']
    net.gen.at[idx,'p_mw']=cap*alpha
    # maybe min <= p; set min_p_mw 0? not needed for rundcpp maybe check
    net.gen.at[idx,'min_p_mw']=min(cap*alpha, net.gen.at[idx,'min_p_mw'])
for idx in net.sgen.index:
    cap=gen.loc[f'sgen_{idx}','p_max_mw']
    net.sgen.at[idx,'p_mw']=cap*alpha
    net.sgen.at[idx,'min_p_mw']=min(cap*alpha, net.sgen.at[idx,'min_p_mw'])
net.load['p_mw']=net.load['p_mw']*h
# add DC? no

pp.rundcpp(net, trafo_model='pi', init='flat')  # maybe init
print(net.res_bus)
print('ext_grid p', net.res_ext_grid)
print('gen sum non slack', net.res_gen.p_mw.sum()+net.res_sgen.p_mw.sum())
print('load sum', net.load.p_mw.sum())
print('res_line')
print(net.res_line[['p_from_mw','p_to_mw']].head())
print(net.res_trafo[['p_hv_mw','p_lv_mw']].head())

# compare flows to limits?
