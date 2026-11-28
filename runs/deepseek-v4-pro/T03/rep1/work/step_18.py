import pandapower as pp, pandas as pd, numpy as np, warnings
warnings.filterwarnings('ignore')
from pandapower.pd2ppc import _pd2ppc
from pandapower.pypower.makeBdc import makeBdc
from pandapower.pypower.idx_bus import PD, QD, GS, BS, BUS_TYPE, VM, VA, LAM_P, LAM_Q, MU_VMAX, MU_VMIN, BASE_KV, ZONE, VMAX, VMIN
from pandapower.pypower.idx_brch import PF, PT, QF, QT, BR_STATUS, RATE_A, RATE_B, RATE_C, TAP, SHIFT, BR_X, BR_B, BR_R, F_BUS, T_BUS

gen_df=pd.read_csv('generators.csv')
net=pp.from_json('network.json')
base_load_total=float(net.load.p_mw.sum()); total_max=float(gen_df.p_max_mw.sum())
x=0
net.gen=net.gen.iloc[0:0].copy(); net.sgen=net.sgen.iloc[0:0].copy(); net.ext_grid=net.ext_grid.iloc[0:0].copy(); net.poly_cost=net.poly_cost.iloc[0:0].copy()
if x!=0: pp.create_load(net,bus=1,p_mw=x,q_mvar=0,name='datacenter')
total_load=base_load_total+x
for _,r in gen_df.iterrows():
    pp.create_sgen(net,bus=int(r.bus),p_mw=float(r.p_max_mw)*total_load/total_max,q_mvar=0,name=str(r.gen_id),controllable=False)
pp.create_ext_grid(net,bus=12,vm_pu=1.0,va_degree=0,min_p_mw=0.0,max_p_mw=0.0,slack_weight=1.0)

ppc, ppci = _pd2ppc(net)
print(type(ppc), ppc.keys())
print('bus matrix shape', ppc['bus'].shape)
print('branch matrix shape', ppc['branch'].shape)
print('bus matrix')
print(ppc['bus'][:5])
print('branch first 5')
print(ppc['branch'][:5,:10])
print('branch x', ppc['branch'][:,BR_X])
print('gen matrix')
print(ppc['gen'][:10])
