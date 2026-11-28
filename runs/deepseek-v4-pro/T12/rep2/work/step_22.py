import pandapower as pp, pandas as pd
net=pp.from_json('network.json'); bg_total=net.load.p_mw.sum(); Psum=3405.0
gen_df=pd.read_csv('generators.csv')
h=1.0; x=151.03202222222203
net.load['p_mw']=net.load['p_mw']*h
if x: pp.create_load(net,bus=7,p_mw=x,q_mvar=0)
total=bg_total*h+x
for _,row in gen_df.iterrows():
    p=row.p_max_mw*total/Psum
    if row.gen_id.startswith('gen_'):
        net.gen.at[int(row.gen_id.split('_')[1]),'p_mw']=p
    elif row.gen_id.startswith('sgen_'):
        net.sgen.at[int(row.gen_id.split('_')[1]),'p_mw']=p
net.line.at[11,'in_service']=False
pp.rundcpp(net,check_connectivity=False,init='flat')
print('ext p',net.res_ext_grid.p_mw[0], 'desired',197*total/Psum)
print('gen+sgen+ext total', net.res_gen.p_mw.sum()+net.res_sgen.p_mw.sum()+net.res_ext_grid.p_mw.sum(), 'load', net.res_load.p_mw.sum())