import pandapower as pp, pandas as pd, numpy as np

net=pp.from_json('network.json')
gen=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
# build dispatch rounded
d=414.7435
x=np.array([20.0,20.0,83.7185,0.0,12.0,155.0,400.0,400.0,50.0,155.0,
20.0,76.0,76.0,20.0,76.0,76.0,100.0,100.0,197.0,197.0,12.0,12.0,12.0,12.0,155.0,50.0,50.0,50.0,50.0,50.0,155.0,350.0,197.0])
gen_ids=gen['gen_id'].tolist()
for i,gid in enumerate(gen_ids):
    typ,num=gid.rsplit('_',1)
    if typ=='gen': net.gen.at[int(num),'p_mw']=x[i]
    elif typ=='sgen': net.sgen.at[int(num),'p_mw']=x[i]
    elif typ=='ext_grid': net.ext_grid.at[int(num),'p_mw']=x[i]
pp.create_load(net, 8, p_mw=d, q_mvar=0, name='data_center')
pp.rundcpp(net)
flows=np.concatenate([net.res_line['p_from_mw'].values, net.res_trafo['p_hv_mw'].values])
norm=limits['normal_mw'].values
print('sum gen', x.sum(), 'load', net.load.p_mw.sum(), 'diff', x.sum()-net.load.p_mw.sum())
print('viol max', np.max(np.abs(flows)-norm))
for i,row in limits.iterrows():
    if abs(abs(flows[i])-row['normal_mw'])<1e-6 or abs(flows[i])>row['normal_mw']-1e-12:
        print(row['branch_id'], flows[i], row['normal_mw'], 'margin', row['normal_mw']-abs(flows[i]))
print('ext_grid res', net.res_ext_grid.p_mw.values)
