import pandapower as pp, numpy as np, pandas as pd
net=pp.from_json('network.json')
gens=pd.read_csv('generators.csv')
load=net.load.groupby('bus').p_mw.sum().reindex(range(24), fill_value=0).values
total_load=load.sum()
x=50.0
scale=(total_load+x)/gens.p_max_mw.sum()
g=gens.p_max_mw.values * scale
slack_bus=int(net.ext_grid.bus.iloc[0])
non_slack_gens=gens[gens.gen_id!='ext_grid_0']
G=np.zeros(24)
for gi,(_,row) in enumerate(non_slack_gens.iterrows()):
    G[int(row.bus)] += g[gi]
# Wait indexing of non_slack_gens rows doesn't match g original order. Need map.
G=np.zeros(24)
for idx,row in gens.iterrows():
    if row.gen_id=='ext_grid_0':
        g_ext=g[idx]
    else:
        G[int(row.bus)] += g[idx]
print('sum G', G.sum(), 'g_ext', g_ext, 'total', total_load+x)

net2=pp.from_json('network.json')
net2.load.drop(net2.load.index, inplace=True)
net2.sgen.drop(net2.sgen.index, inplace=True)
net2.gen.drop(net2.gen.index, inplace=True)
for i,val in enumerate(load):
    pp.create_load(net2, i, p_mw=float(val), q_mvar=0, name=f'L{i}')
pp.create_load(net2, 1, p_mw=float(x), q_mvar=0, name='dc')
for idx,row in gens.iterrows():
    if row.gen_id!='ext_grid_0':
        pp.create_sgen(net2, int(row.bus), p_mw=float(g[idx]), q_mvar=0, name=row.gen_id)
pp.rundcpp(net2, check_connectivity=False, init='flat')
print('ext_grid result', net2.res_ext_grid.p_mw.values, 'expected', g_ext)
Bbus=net2._ppc['internal']['Bbus'].toarray()
Bf=net2._ppc['internal']['Bf'].toarray()
Pbusinj=np.asarray(net2._ppc['internal']['Pbusinj']).flatten()
Pfinj=np.asarray(net2._ppc['internal']['Pfinj']).flatten()
print('inj max', np.max(np.abs(Pbusinj)), np.max(np.abs(Pfinj)))
ref=slack_bus
non=[i for i in range(24) if i!=ref]
Bred=Bbus[np.ix_(non,non)]
PTDF_red=Bf[:,non] @ np.linalg.inv(Bred)
PTDF=np.zeros((Bf.shape[0],24)); PTDF[:,non]=PTDF_red
P_mw=G.copy() - load.copy()
P_mw[1]-=x
f_pred=PTDF @ P_mw + 100*(Pfinj - PTDF_red @ Pbusinj[non])
# collect flows in same branch order as ppc (in-service lines then trafos)
flows=[]
for idx in net2.res_line.index:
    if net2.line.loc[idx,'in_service']:
        flows.append(net2.res_line.loc[idx,'p_from_mw'])
for idx in net2.res_trafo.index:
    if net2.trafo.loc[idx,'in_service']:
        flows.append(net2.res_trafo.loc[idx,'p_hv_mw'])
flows=np.array(flows)
print('pred', f_pred.shape, 'res', flows.shape)
print('max diff', np.max(np.abs(flows-f_pred)))
print('pred first', f_pred[:5])
print('res first', flows[:5])
