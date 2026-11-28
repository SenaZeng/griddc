import pandapower as pp, pandas as pd, numpy as np, warnings
warnings.filterwarnings('ignore')
gen_df=pd.read_csv('generators.csv'); lim_df=pd.read_csv('limits.csv')
net0=pp.from_json('network.json')
base_load_total=float(net0.load.p_mw.sum()); total_max=float(gen_df.p_max_mw.sum())

def build_net(x):
    net=pp.from_json('network.json')
    net.gen=net.gen.iloc[0:0].copy(); net.sgen=net.sgen.iloc[0:0].copy(); net.ext_grid=net.ext_grid.iloc[0:0].copy(); net.poly_cost=net.poly_cost.iloc[0:0].copy()
    if x!=0:
        pp.create_load(net,bus=1,p_mw=x,q_mvar=0,name='datacenter')
    total_load=base_load_total+x
    for _,r in gen_df.iterrows():
        pp.create_sgen(net,bus=int(r.bus),p_mw=float(r.p_max_mw)*total_load/total_max,q_mvar=0,name=str(r.gen_id),controllable=False)
    pp.create_ext_grid(net,bus=12,vm_pu=1.0,va_degree=0,min_p_mw=0.0,max_p_mw=0.0,slack_weight=1.0)
    return net

def run_line8(net):
    net.line.at[8,'in_service']=False
    pp.rundcpp(net,trafo_model='t',check_connectivity=False,init='flat')
    return float(net.res_line.at[0,'p_from_mw'])

for x in [144.898070109983, 144.898070109983+0.0001, 144.898070109983+0.001]:
    net=build_net(x)
    f=run_line8(net)
    print('x',x,'line_0 flow out line_8', f, 'limit', float(lim_df.loc[lim_df.branch_id=='line_0','emergency_mw'].iloc[0]), 'viol', abs(f)-float(lim_df.loc[lim_df.branch_id=='line_0','emergency_mw'].iloc[0]))
