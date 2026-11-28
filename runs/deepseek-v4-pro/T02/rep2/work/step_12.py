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
gen_ids=gen['gen_id'].tolist()
for i,gid in enumerate(gen_ids):
    typ,num=gid.rsplit('_',1)
    if typ=='gen':
        net2.gen.at[int(num),'p_mw']=x[i]
    elif typ=='sgen':
        net2.sgen.at[int(num),'p_mw']=x[i]
    elif typ=='ext_grid':
        # do not force ext_grid; but record
        net2.ext_grid.at[int(num),'p_mw']=x[i]
    else:
        print('unknown',gid)
# add DC load only once: original loads remain
pp.create_load(net2, d_bus, p_mw=d, q_mvar=0, name='data_center')
print('total load p_mw', net2.load.p_mw.sum(), 'expected', load_by_bus.sum()+d)
pp.rundcpp(net2)
flows_pf=np.concatenate([net2.res_line['p_from_mw'].values, net2.res_trafo['p_hv_mw'].values])
inj_excl=G_excl@x - L_excl - e8*d
flows_pred=K@inj_excl
print('flow diff max', np.max(np.abs(flows_pf-flows_pred)))
print('ext_grid result', net2.res_ext_grid['p_mw'].values.ravel(), 'expected x', x[gen_ids.index('ext_grid_0')])
print('total gen res', net2.res_gen.p_mw.sum()+net2.res_sgen.p_mw.sum()+net2.res_ext_grid.p_mw.sum())
print('viol max', np.max(np.abs(flows_pf)-norm))
for i,row in limits.iterrows():
    if abs(abs(flows_pf[i])-row['normal_mw'])<1e-4:
        print('bind', row['branch_id'], flows_pf[i], row['normal_mw'])
print('x zeros or caps check:')
for i,gid in enumerate(gen_ids):
    if x[i]<1e-7 or abs(x[i]-gen['p_max_mw'][i])<1e-7:
        pass
print('done')
