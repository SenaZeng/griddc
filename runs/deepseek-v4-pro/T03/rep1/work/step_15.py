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

def flow_line0_out8(x):
    net=build_net(x)
    net.line.at[8,'in_service']=False
    pp.rundcpp(net,trafo_model='t',check_connectivity=False,init='flat')
    return float(net.res_line.at[0,'p_from_mw'])

f0=flow_line0_out8(0)
f1=flow_line0_out8(1)
limit=float(lim_df.loc[lim_df.branch_id=='line_0','emergency_mw'].iloc[0])
x_exact=(limit-f0)/(f1-f0)
print('f0',f0,'f1',f1,'slope',f1-f0,'limit',limit,'x_exact',repr(x_exact))
# check
for x in [x_exact, np.nextafter(x_exact, np.inf)]:
    print(x, flow_line0_out8(x), 'viol', flow_line0_out8(x)-limit)
