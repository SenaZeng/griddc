import pandapower as pp, numpy as np, pandas as pd
from pandapower.pd2ppc import _pd2ppc
from pandapower.pypower.makeBdc import makeBdc
from pandapower.pypower.idx_bus import *
from pandapower.pypower.idx_brch import *

net=pp.from_json('network.json')
gen_df=pd.read_csv('generators.csv').set_index('gen_id')
total_cap=gen_df.p_max_mw.sum()
h=1.0; P=0.0
B0=net.load.p_mw.sum()
alpha=(h*B0+P)/total_cap
# set gen/sgen/load
for idx in net.gen.index:
    cap=gen_df.loc[f'gen_{idx}','p_max_mw']
    net.gen.at[idx,'p_mw']=cap*alpha
    net.gen.at[idx,'min_p_mw']=0 # avoid min violations for test
for idx in net.sgen.index:
    cap=gen_df.loc[f'sgen_{idx}','p_max_mw']
    net.sgen.at[idx,'p_mw']=cap*alpha
    net.sgen.at[idx,'min_p_mw']=0
net.load['p_mw']=net.load['p_mw']*h
pp.rundcpp(net, init='flat')
res_flow=np.r_[net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values]
print('pandapower flows (MW):')
print(np.round(res_flow,6))

# Build PTDF
ppc=_pd2ppc(net)[0]
baseMVA=ppc['baseMVA']; bus=ppc['bus']; branch=ppc['branch']
Bbus, Bf, Pbusinj, Pfinj, Cft = makeBdc(bus, branch)
Bbus_d=Bbus.toarray(); Bf_d=Bf.toarray()
Pbusinj=Pbusinj.toarray().flatten() if hasattr(Pbusinj,'toarray') else np.asarray(Pbusinj).flatten()
Pfinj=Pfinj.toarray().flatten() if hasattr(Pfinj,'toarray') else np.asarray(Pfinj).flatten()
slack=12
nb=Bbus_d.shape[0]
non_slack=[i for i in range(nb) if i!=slack]
Bred=Bbus_d[np.ix_(non_slack,non_slack)]
# injection vector full MW net: gen - load. Need compute per bus, including slack ext_grid share.
cap_by_bus=gen_df.groupby('bus').p_max_mw.sum()
load_by_bus=net.load.groupby('bus').p_mw.sum()
Pnet_full=np.zeros(nb)
for b in range(nb):
    gen_inj=cap_by_bus.get(b,0.0)*alpha
    load=load_by_bus.get(b,0.0)
    Pnet_full[b]=gen_inj-load
print('sum Pnet MW', Pnet_full.sum())
# But our PTDF formula uses Pnet on non-slack? Let's derive with slack included.
# With slack angle zero: Bbus * Va + Pbusinj? Actually dcpf solves Bbus[non]*Va[non] = Pbus[non] (P in p.u.) -? Wait dcpf ref_matrix = Pbus[pvpq] - B[pvpq,ref]*Va0[ref]; no Pbusinj. But pandapower dcpf adds Pbusinj? Need inspect rundcpp. Let's check.
print('Pbusinj max', np.abs(Pbusinj).max(), 'Pfinj max', np.abs(Pfinj).max())

# dcpf: Va[non] = Bred^{-1} * (Pbus_pu[non])  (since Va0[ref]=0). No Pbusinj! But makeBdc says Pbus = Bbus*Va + PBusinj => Va = Bbus^-1 (Pbus - PBusinj).
# Let's inspect pandapower's rundcpp code to see how Pbusinj used.
import inspect
import pandapower.powerflow as pf
print(inspect.getsource(pf._rundcpp))
