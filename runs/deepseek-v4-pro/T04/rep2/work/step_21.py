import pandapower as pp, numpy as np, pandas as pd
net=pp.from_json('network.json')

# build a simple balanced dispatch satisfying capacities maybe
gens=pd.read_csv('generators.csv')
load=net.load.groupby('bus').p_mw.sum().reindex(range(24), fill_value=0).values
total_load=load.sum()
x=50.0
# choose g as proportional pmax scaled
g=gens.p_max_mw.values * ((total_load+x)/gens.p_max_mw.sum())
# ensure capacities naturally
print('sum g', g.sum(), 'target', total_load+x)
# map non-slack generation per bus
slack_bus=net.ext_grid.bus.iloc[0]
non_slack_gens=gens[gens.gen_id!='ext_grid_0']
G=np.zeros(24)
for _,row in non_slack_gens.iterrows():
    G[int(row.bus)] += g[gens.gen_id==row.gen_id].values[0]
# ext grid dispatch
g_ext = (total_load+x) - non_slack_gens.p_max_mw.values.sum()*((total_load+x)/gens.p_max_mw.sum())
print('g_ext', g_ext)
# Setup net
net2=pp.from_json('network.json')
# clear loads, sgens, gens except ext_grid
net2.load.drop(net2.load.index, inplace=True)
net2.sgen.drop(net2.sgen.index, inplace=True)
net2.gen.drop(net2.gen.index, inplace=True)
# add loads per bus
for i,val in enumerate(load):
    if val>0:
        pp.create_load(net2, i, p_mw=float(val), q_mvar=0, name=f'L{i}')
    elif val<0:
        pp.create_load(net2, i, p_mw=float(val), q_mvar=0)
# add data center at bus1
pp.create_load(net2, 1, p_mw=x, q_mvar=0, name='dc')
# add sgens for non slack
for _,row in non_slack_gens.iterrows():
    pp.create_sgen(net2, int(row.bus), p_mw=float(g[gens.gen_id==row.gen_id].values[0]), q_mvar=0, name=row.gen_id)
pp.rundcpp(net2, check_connectivity=False, init='flat')
print('ext_grid result', net2.res_ext_grid.p_mw.values)
# Compare flows from net2 to PTDF from net2 internal
# get internal from run
Bbus=net2._ppc['internal']['Bbus'].toarray()
Bf=net2._ppc['internal']['Bf'].toarray()
Pbusinj=net2._ppc['internal']['Pbusinj'].toarray().flatten() if hasattr(net2._ppc['internal']['Pbusinj'],'toarray') else np.asarray(net2._ppc['internal']['Pbusinj']).flatten()
Pfinj=net2._ppc['internal']['Pfinj'].toarray().flatten() if hasattr(net2._ppc['internal']['Pfinj'],'toarray') else np.asarray(net2._ppc['internal']['Pfinj']).flatten()
print('Pbusinj max', np.max(np.abs(Pbusinj)), 'Pfinj max', np.max(np.abs(Pfinj)))
ref=slack_bus
non=[i for i in range(24) if i!=ref]
Bred=Bbus[np.ix_(non,non)]
PTDF_red=Bf[:,non] @ np.linalg.inv(Bred)
PTDF=np.zeros((Bf.shape[0],24)); PTDF[:,non]=PTDF_red
# injection P_MW for all buses from net2? load/sgen
P_mw=G.copy() # non-slack generation only
P_mw -= load.copy()
P_mw[1]-=x
# slack injection unknown but col zero
f_pred=PTDF @ P_mw + 100*(Pfinj - PTDF_red @ Pbusinj[non])
# get ppc branch flows from internal result, from column PF? Let's use res_line/res_trafo in original order
# build branch flow result in ppc row order for in-service branches
# mapping from net2._pd2ppc_lookups['branch'] is not enough. Instead compare to net2.res_line/trafo.
flows=[]
for idx in net2.res_line.index:
    flows.append(net2.res_line.loc[idx,'p_from_mw'])
for idx in net2.res_trafo.index:
    flows.append(net2.res_trafo.loc[idx,'p_hv_mw'])
flows=np.array(flows)
print('n branches pred', len(f_pred), 'res', len(flows))
print('max diff', np.max(np.abs(flows-f_pred)))
print('first pred', f_pred[:5])
print('first res ', flows[:5])
