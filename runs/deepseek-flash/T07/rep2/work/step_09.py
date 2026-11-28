import pandapower as pp, pandas as pd, numpy as np, json
net=pp.from_json('network.json')
gen=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
Psum=gen.p_max_mw.sum()
DC_BUS=6

def make_net(h,pdc):
    n=pp.from_json('network.json')
    D=h*n.load.p_mw.sum()+pdc
    n.load['p_mw']=n.load.p_mw*h
    n.load.loc[len(n.load)]={'name':'dc','bus':DC_BUS,'p_mw':pdc,'q_mvar':0.0,'scaling':1.0,'in_service':True,'type':None,'controllable':False,'sn_mva':np.nan,
        'const_z_p_percent':0.0,'const_z_q_percent':0.0,'const_i_p_percent':0.0,'const_i_q_percent':0.0}
    for _,r in gen.iterrows():
        gid=r.gen_id; pm=r.p_max_mw; p=pm*D/Psum
        if gid.startswith('gen_'):
            n.gen.loc[int(gid.split('_')[-1]),'p_mw']=p
        elif gid.startswith('sgen_'):
            n.sgen.loc[int(gid.split('_')[-1]),'p_mw']=p
        else:
            pass
    return n

n=make_net(1.0,0.0)
print(n.bus.in_service.all(), n.load.p_mw.sum(), n.sgen.p_mw.sum()+n.gen.p_mw.sum())
try:
    pp.rundcpp(n)
    print('ok')
    print(n.res_line[['p_from_mw','p_to_mw']].head())
    print(n.res_trafo[['p_hv_mw','p_lv_mw']].to_string())
    print(n.res_bus.p_mw.sum(), n.res_ext_grid)
except Exception as e:
    print('ERR',type(e),e)
