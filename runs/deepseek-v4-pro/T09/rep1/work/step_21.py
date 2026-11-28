import pandapower as pp, pandas as pd, numpy as np
net=pp.from_json('network.json')
gen_df=pd.read_csv('generators.csv')
Gtot=gen_df.p_max_mw.sum(); G_bus=gen_df.groupby('bus').p_max_mw.sum()
Lh=net.load.groupby('bus').p_mw.sum().sum()

def build_slack_at(slack_bus=0):
    n=net.deepcopy()
    n.ext_grid['in_service']=False
    pp.create_ext_grid(n, slack_bus, vm_pu=1.0, min_p_mw=-9999, max_p_mw=9999, name='slack')
    for idx in n.load.index:
        n.load.at[idx,'p_mw']=0.0; n.load.at[idx,'q_mvar']=0
    for idx in n.gen.index:
        n.gen.at[idx,'p_mw']=0; n.gen.at[idx,'vm_pu']=1.0
    for idx in n.sgen.index:
        n.sgen.at[idx,'p_mw']=0; n.sgen.at[idx,'q_mvar']=0
    pp.create_load(n,0,p_mw=1.0,q_mvar=0)
    for bus,gmax in G_bus.items():
        pp.create_gen(n,bus,p_mw=gmax*1.0/Gtot,max_p_mw=gmax,min_p_mw=0,vm_pu=1.0,slack=False)
    return n
for sb in [0,12,6]:
    n=build_slack_at(sb)
    pp.rundcpp(n, init='flat')
    print('slack',sb,'res_ext_grid', n.res_ext_grid.to_string())
    print('line0 flow', n.res_line.p_from_mw.values[0], 'line1', n.res_line.p_from_mw.values[1], 'line9', n.res_line.p_from_mw.values[9])
