import pandapower as pp, pandas as pd, numpy as np, json
from scipy.optimize import linprog

net=pp.from_json('network.json')
gen=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
K=np.load('K_t.npy')
with open('mapping.json') as f: mapping=json.load(f)
slack_bus=mapping['slack_bus']; non_slack=mapping['non_slack']
nbus=len(net.bus)
load_by_bus=net.load.groupby('bus')['p_mw'].sum().reindex(range(nbus), fill_value=0.0).values
nG=len(gen)
G_excl=np.zeros((len(non_slack), nG))
for k,row in gen.iterrows():
    b=int(row['bus'])
    if b!=slack_bus:
        G_excl[non_slack.index(b),k]=1.0
d_bus=8
e8=np.zeros(len(non_slack)); e8[non_slack.index(d_bus)]=1.0
L_excl=np.array([load_by_bus[b] for b in non_slack])
KG=K@G_excl; Ke=K@e8; KL=K@L_excl
norm=limits['normal_mw'].values
c=np.zeros(nG+1); c[-1]=-1
bounds=[(0,row['p_max_mw']) for _,row in gen.iterrows()]+[(0,None)]
A_eq=np.zeros((1,nG+1)); A_eq[0,:nG]=1; A_eq[0,-1]=-1
b_eq=[load_by_bus.sum()]
A1=np.hstack([KG, -Ke.reshape(-1,1)]); b1=norm+KL
A2=np.hstack([-KG, Ke.reshape(-1,1)]); b2=norm-KL
res=linprog(c,A_ub=np.vstack([A1,A2]),b_ub=np.concatenate([b1,b2]),A_eq=A_eq,b_eq=b_eq,bounds=bounds,method='highs')
x=res.x[:nG]; d=res.x[-1]
print('success', res.success, 'd', d)
# Build validation net
net2=pp.from_json('network.json')
# add DC load at bus 8
net2.load.loc[net2.load.bus==8, 'p_mw'] += d  # add to existing bus 8 load (maybe multiple loads at bus 8? let's check)
# Wait net.load may have multiple rows for bus8? There is one load at bus8 row 8. But group sum. Adding to row with bus8 okay.
# But if multiple, would need adjust. Let's handle by create_load.
# We'll instead create a new load at bus8 for d and leave original.
# Remove all existing gen/sgen first? We need set values.
# Map gen_id rows to net.gen / net.sgen / net.ext_grid by type and order.
# The CSV rows order: gen rows first in same order as net.gen, then sgen rows in same order as net.sgen, then ext_grid.
print(net2.gen[['bus','p_mw']])
print(net2.sgen[['bus','p_mw']])
# set gen
gen_part=gen[gen['gen_id'].str.startswith('gen_')].copy()
sgen_part=gen[gen['gen_id'].str.startswith('sgen_')].copy()
ext_part=gen[gen['gen_id'].str.startswith('ext_grid_')].copy()
print(len(gen_part), len(net2.gen), len(sgen_part), len(net2.sgen), len(ext_part), len(net2.ext_grid))
# set p_mw
for i,row in gen_part.iterrows():
    k=gen.index.get_loc(i)  # index in gen dataframe
    # Better locate position by original row order? We used x order from gen.iterrows(). Use gen_id list.
gen_ids=gen['gen_id'].tolist()
for i,gid in enumerate(gen_ids):
    if gid.startswith('gen_'):
        idx=int(gid.split('_')[1])
        net2.gen.at[idx,'p_mw']=x[i]
    elif gid.startswith('sgen_'):
        idx=int(gid.split('_')[1])
        net2.sgen.at[idx,'p_mw']=x[i]
    elif gid.startswith('ext_grid_'):
        idx=int(gid.split('_')[1])
        # don't set? set as initial maybe
        net2.ext_grid.at[idx,'p_mw']=x[i]
# add DC load
pp.create_load(net2, d_bus, p_mw=d, q_mvar=0, name='data_center')
# run DC
pp.rundcpp(net2)
line_f=net2.res_line['p_from_mw'].values
trafo_f=net2.res_trafo['p_hv_mw'].values
flows_pf=np.concatenate([line_f,trafo_f])
# predicted
inj_excl=G_excl@x - L_excl - e8*d
flows_pred=K@inj_excl
print('flow diff max', np.max(np.abs(flows_pf-flows_pred)))
print('ext_grid result', net2.res_ext_grid[['p_mw']].values.ravel(), 'expected', x[gen_ids.index('ext_grid_0')])
print('gen sum from net?', net2.res_gen.p_mw.sum()+net2.res_sgen.p_mw.sum()+net2.res_ext_grid.p_mw.sum())
print('total load', net2.load.p_mw.sum())
print('viol', np.max(np.abs(flows_pf)-norm))
for i,row in limits.iterrows():
    if abs(abs(flows_pf[i])-row['normal_mw'])<1e-4:
        print('bind', row['branch_id'], flows_pf[i], row['normal_mw'])
