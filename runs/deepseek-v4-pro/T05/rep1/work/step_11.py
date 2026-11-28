import pandapower as pp, pandas as pd
net=pp.from_json('network.json')
gens=pd.read_csv('generators.csv')
L=float(net.load.p_mw.sum()); S=float(gens.p_max_mw.sum()); Pdc=106.80738385818337
alpha=(L+Pdc)/S
net.gen.in_service=False; net.sgen.in_service=False; net.ext_grid.in_service=False
for _,row in gens.iterrows():
    if row.gen_id=='ext_grid_0': continue
    pp.create_sgen(net, bus=int(row.bus), p_mw=float(row.p_max_mw)*alpha, q_mvar=0, name=row.gen_id, in_service=True)
ext=gens[gens.gen_id=='ext_grid_0'].iloc[0]
net.ext_grid.loc[0,'in_service']=True; net.ext_grid.loc[0,'bus']=int(ext.bus)
net.ext_grid.loc[0,'max_p_mw']=float(ext.p_max_mw); net.ext_grid.loc[0,'min_p_mw']=0.0
pp.create_load(net,bus=2,p_mw=Pdc,q_mvar=0,name='dc',scaling=1.0,in_service=True)
pp.rundcpp(net, trafo_model='pi', check_connectivity=False, init='flat')
print('normal ext res', net.res_ext_grid.p_mw.iloc[0], 'desired', 197*alpha)
# outage line_21
net2=pp.from_json('network.json')
net2.gen.in_service=False; net2.sgen.in_service=False; net2.ext_grid.in_service=False
for _,row in gens.iterrows():
    if row.gen_id=='ext_grid_0': continue
    pp.create_sgen(net2, bus=int(row.bus), p_mw=float(row.p_max_mw)*alpha, q_mvar=0, name=row.gen_id, in_service=True)
net2.ext_grid.loc[0,'in_service']=True; net2.ext_grid.loc[0,'bus']=int(ext.bus)
net2.ext_grid.loc[0,'max_p_mw']=float(ext.p_max_mw); net2.ext_grid.loc[0,'min_p_mw']=0.0
pp.create_load(net2,bus=2,p_mw=Pdc,q_mvar=0,name='dc',scaling=1.0,in_service=True)
net2.line.loc[21,'in_service']=False
pp.rundcpp(net2, trafo_model='pi', check_connectivity=False, init='flat')
print('outage ext res', net2.res_ext_grid.p_mw.iloc[0], 'desired', 197*alpha)
print('sgen sum normal', net.res_sgen.p_mw.sum(), 'load sum', net.res_load.p_mw.sum())
print('sgen sum out', net2.res_sgen.p_mw.sum(), 'load sum out', net2.res_load.p_mw.sum())
