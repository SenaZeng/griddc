import pandapower as pp, pandas as pd, numpy as np, warnings
warnings.filterwarnings('ignore')
gen_df=pd.read_csv('generators.csv'); lim_df=pd.read_csv('limits.csv')
net0=pp.from_json('network.json')
base_load_total=float(net0.load.p_mw.sum()); total_max=float(gen_df.p_max_mw.sum())

def build_net(x, elem='sgen'):
    net=pp.from_json('network.json')
    net.gen=net.gen.iloc[0:0].copy(); net.sgen=net.sgen.iloc[0:0].copy(); net.ext_grid=net.ext_grid.iloc[0:0].copy(); net.poly_cost=net.poly_cost.iloc[0:0].copy()
    if x!=0:
        pp.create_load(net,bus=1,p_mw=x,q_mvar=0,name='datacenter')
    total_load=base_load_total+x
    for _,r in gen_df.iterrows():
        p=float(r.p_max_mw)*total_load/total_max
        if elem=='sgen':
            pp.create_sgen(net,bus=int(r.bus),p_mw=p,q_mvar=0,name=str(r.gen_id),controllable=False)
        else:
            pp.create_gen(net,bus=int(r.bus),p_mw=p,min_p_mw=0,max_p_mw=float(r.p_max_mw),name=str(r.gen_id),controllable=False)
    pp.create_ext_grid(net,bus=12,vm_pu=1.0,va_degree=0,min_p_mw=0.0,max_p_mw=0.0,slack_weight=1.0)
    return net

for elem in ['sgen','gen']:
    net=build_net(0,elem)
    pp.rundcpp(net,trafo_model='t',check_connectivity=False,init='flat')
    print(elem, 'line0', net.res_line.at[0,'p_from_mw'], 'trafo0', net.res_trafo.at[0,'p_hv_mw'])
