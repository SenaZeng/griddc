import numpy as np, pandas as pd, pandapower as pp, copy

d=np.load('ptdf.npz', allow_pickle=True)
normal_ptdf=d['normal_ptdf']
non_slack=d['non_slack_buses'].astype(int)
slack=int(d['slack_bus'])
branch_ids=list(d['branch_ids'])
line_indices=d['line_indices'].astype(int)
trafo_indices=d['trafo_indices'].astype(int)
print('slack', slack, 'non_slack', non_slack)

gen_df=pd.read_csv('generators.csv')
# background load
net0=pp.from_json('network.json')
bg=net0.load.groupby('bus')['p_mw'].sum().to_dict()
print('bg', bg)
# choose random Pg for units; ensure ext equal pandapower slack output? we need sum(Pg)=total load+Pdc. Pick non ext random, then ext.
rng=np.random.default_rng(0)
n=len(gen_df)
p=np.zeros(n)
for i,row in enumerate(gen_df.itertuples()):
    bid=row.gen_id
    if bid.startswith('ext_grid'):
        p[i]=0
    else:
        # random 0..max
        p[i]=rng.uniform(0, row.p_max_mw)
Pdc=100.0
total_load=net0.load.p_mw.sum()
p[gen_df.gen_id=='ext_grid_0']=total_load+Pdc - p[gen_df.gen_id!='ext_grid_0'].sum()
print('Pdc',Pdc,'ext p',p[gen_df.gen_id=='ext_grid_0'])
print('sum balance', p.sum(), total_load+Pdc)
# compute I non slack
bus_of=gen_df.bus.to_numpy()
I=np.zeros(len(non_slack))
for idx,b in enumerate(non_slack):
    I[idx] = p[bus_of==b].sum() - bg.get(b,0) - (Pdc if b==1 else 0)
print('I sum (should be -Islack)', I.sum())
flows_pred=normal_ptdf @ I
print('pred flows first', flows_pred[:10])

# run pandapower with dispatch
net=copy.deepcopy(net0)
# set loads to background (already)
# add Pdc load at bus 1
if Pdc>0:
    pp.create_load(net, 1, p_mw=Pdc, name='dc')
# set gen and sgen p
for i,row in gen_df.iterrows():
    bid=row.gen_id
    val=p[i]
    if bid.startswith('gen_'):
        gidx=int(bid.split('_')[1])
        net.gen.at[gidx,'p_mw']=val
    elif bid.startswith('sgen_'):
        sidx=int(bid.split('_')[1])
        net.sgen.at[sidx,'p_mw']=val
    elif bid.startswith('ext_grid'):
        pass
pp.rundcpp(net, trafo_model='pi', check_connectivity=False, init='flat')
flows_pp=[]
for idx in line_indices:
    flows_pp.append(net.res_line.at[idx,'p_from_mw'])
for idx in trafo_indices:
    flows_pp.append(net.res_trafo.at[idx,'p_hv_mw'])
flows_pp=np.array(flows_pp)
print('pp ext', net.res_ext_grid.p_mw.iloc[0])
print('pp flows first', flows_pp[:10])
print('max diff', np.max(np.abs(flows_pp-flows_pred)))
print('diff all', flows_pp-flows_pred)
