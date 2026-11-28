import pandapower as pp, numpy as np, pandas as pd
from pandapower.pd2ppc import _pd2ppc
from pandapower.pypower.makeBdc import makeBdc
from pandapower.pypower.idx_bus import *
from pandapower.pypower.idx_brch import *

net=pp.from_json('network.json')
gen_df=pd.read_csv('generators.csv').set_index('gen_id')
total_cap=gen_df.p_max_mw.sum(); h=1.0; P=0.0; B0=net.load.p_mw.sum()
alpha=(h*B0+P)/total_cap
for idx in net.gen.index:
    cap=gen_df.loc[f'gen_{idx}','p_max_mw']; net.gen.at[idx,'p_mw']=cap*alpha; net.gen.at[idx,'min_p_mw']=0
for idx in net.sgen.index:
    cap=gen_df.loc[f'sgen_{idx}','p_max_mw']; net.sgen.at[idx,'p_mw']=cap*alpha; net.sgen.at[idx,'min_p_mw']=0
net.load['p_mw']=net.load['p_mw']*h
pp.rundcpp(net, init='flat')
res_flow=np.r_[net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values]

ppc=_pd2ppc(net)[0]; baseMVA=ppc['baseMVA']; bus=ppc['bus']; branch=ppc['branch']
Bbus, Bf, Pbusinj, Pfinj, Cft = makeBdc(bus, branch)
Bbus_d=Bbus.toarray(); Bf_d=Bf.toarray()
Pbusinj=np.asarray(Pbusinj.toarray()).flatten() if hasattr(Pbusinj,'toarray') else np.asarray(Pbusinj).flatten()
Pfinj=np.asarray(Pfinj.toarray()).flatten() if hasattr(Pfinj,'toarray') else np.asarray(Pfinj).flatten()
print('shift inj max', np.abs(Pbusinj).max(), np.abs(Pfinj).max())
slack=12; nb=Bbus_d.shape[0]; non=[i for i in range(nb) if i!=slack]
Bred=Bbus_d[np.ix_(non,non)]
# PTDF full matrix MW (slack column zero, others: Bf_non @ inv(Bred) * baseMVA)
PTDF=np.zeros((Bf_d.shape[0], nb))
PTDF[:, non] = baseMVA * (Bf_d[:, non] @ np.linalg.inv(Bred))
# net injection full MW
cap_by_bus=gen_df.groupby('bus').p_max_mw.sum()
load_by_bus=net.load.groupby('bus').p_mw.sum()
Pnet=np.zeros(nb)
for b in range(nb): Pnet[b]=cap_by_bus.get(b,0)*alpha - load_by_bus.get(b,0)
flow_ptdf=PTDF@Pnet
print('flow_ptdf:')
print(np.round(flow_ptdf,6))
print('diff max', np.max(np.abs(flow_ptdf-res_flow)))
print('diff')
print(np.round(flow_ptdf-res_flow,6))
