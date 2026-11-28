import pandapower as pp
import pandas as pd
import numpy as np
import copy, json
from pathlib import Path
net=pp.from_json('network.json')
PTDF=np.load('PTDF.npy')
load_by_bus=np.load('load_by_bus.npy')
buses=list(net.bus.index); slack=int(net.ext_grid.iloc[0]['bus']); bidx={b:i for i,b in enumerate(buses)}
# random dispatch from LP solution? set non-slack gens maybe random; easiest: use current net with random gen/load
np.random.seed(0)
n=copy.deepcopy(net)
# set random load at all non-slack buses? Actually net already has loads. Set random sgen/gen at non-slack, leave slack load.
# We'll set all existing gen/sgen p random within max, keep loads original.
for idx in n.gen.index:
    n.gen.at[idx,'p_mw']=np.random.uniform(0, float(n.gen.at[idx,'max_p_mw']))
for idx in n.sgen.index:
    n.sgen.at[idx,'p_mw']=np.random.uniform(0, float(n.sgen.at[idx,'max_p_mw']))
pp.rundcpp(n, init='flat')
f_actual=np.r_[n.res_line['p_from_mw'].values, n.res_trafo['p_hv_mw'].values]
# compute P_bus for all buses incl slack? PTDF with slack col zero and loads
P_bus=np.zeros(len(buses))
for idx in n.gen.index:
    P_bus[bidx[int(n.gen.at[idx,'bus'])]] += n.gen.at[idx,'p_mw']
for idx in n.sgen.index:
    P_bus[bidx[int(n.sgen.at[idx,'bus'])]] += n.sgen.at[idx,'p_mw']
for idx in n.load.index:
    P_bus[bidx[int(n.load.at[idx,'bus'])]] -= n.load.at[idx,'p_mw']
# slack bus net injection from ext_grid? We don't add ext_grid because PTDF slack col zero, but for comparison PTDF@P_bus without ext_grid? Need include ext_grid injection too but slack col zero. Add it anyway no effect.
P_bus[bidx[slack]] += n.res_ext_grid.p_mw.iloc[0]
f_pred=PTDF@P_bus
err=np.abs(f_actual-f_pred).max()
print('max err random', err)
print('first few actual/pred')
print(np.c_[f_actual[:5], f_pred[:5]])
