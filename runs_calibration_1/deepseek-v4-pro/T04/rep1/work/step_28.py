import pandapower as pp, numpy as np, pandas as pd, json, copy
sol=json.load(open('lp_dispatch.json')); dc=sol['value']; dispatch=sol['dispatch']
net=pp.from_json('network.json')
for _,r in pd.read_csv('generators.csv').iterrows():
    name=r['gen_id']; val=dispatch[name]
    if name.startswith('gen_'):
        net.gen.loc[int(name.split('_')[1]),'p_mw']=val
    elif name.startswith('sgen_'):
        net.sgen.loc[int(name.split('_')[1]),'p_mw']=val
    elif name=='ext_grid_0':
        net.ext_grid.loc[0,'p_mw']=val
pp.create_load(net,1,p_mw=dc,q_mvar=0)
pp.rundcpp(net, check_connectivity=False)
print('res_ext_grid', net.res_ext_grid)
print('gen sum', net.gen.p_mw.sum()+net.sgen.p_mw.sum()+net.ext_grid.p_mw.sum())
print('load sum', net.load.p_mw.sum())
print('res_bus p sum', net.res_bus.p_mw.sum())
print('max gen p', net.res_gen.p_mw.max() if not net.res_gen.empty else None)
print('res_sgen max', net.res_sgen.p_mw.max() if not net.res_sgen.empty else None)