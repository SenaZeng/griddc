import pandapower as pp, pandas as pd, numpy as np, copy, warnings, traceback
warnings.filterwarnings('ignore')
net0=pp.from_json('network.json')
gdf=pd.read_csv('generators.csv')
P_L=net0.load.p_mw.sum(); P_tot=gdf.p_max_mw.sum()
net=pp.from_json('network.json')
for tbl in ['gen','sgen','ext_grid']:
    if len(net[tbl])>0: net[tbl]['in_service']=False
pp.create_ext_grid(net,0,vm_pu=1.0,name='slack')
pp.create_load(net,2,p_mw=0.0,q_mvar=0.0,name='dc')
for _,row in gdf.iterrows():
    pp.create_gen(net,int(row['bus']),p_mw=0.0,vm_pu=1.0,name=str(row['gen_id']),max_p_mw=float(row['p_max_mw']),min_p_mw=0.0)
name2pmax=dict(zip(gdf.gen_id,gdf.p_max_mw))
def set_dispatch(n,D):
    alpha=(P_L+D)/P_tot
    for idx,row in n.gen.iterrows():
        name=row['name']
        if name in name2pmax:
            n.gen.at[idx,'p_mw']=name2pmax[name]*alpha
        else:
            n.gen.at[idx,'p_mw']=0.0
    n.load.loc[n.load.name=='dc','p_mw']=D
n=copy.deepcopy(net)
set_dispatch(n,0.0)
print('gen sum', n.gen.loc[n.gen.in_service,'p_mw'].sum())
print('load sum', n.load.loc[n.load.in_service,'p_mw'].sum())
print('ext grids', n.ext_grid)
try:
    pp.rundcpp(n, check_connectivity=True)
    print('ok')
except Exception as e:
    print('ERROR', e)
    traceback.print_exc()
