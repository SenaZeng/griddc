import pandapower as pp, pandas as pd, numpy as np
UNITS=pd.read_csv('generators.csv'); L0=pp.from_json('network.json').load.p_mw.sum(); PT=UNITS.p_max_mw.sum()
def make(Pdc, slack_bus):
    net=pp.from_json('network.json'); tot=L0+Pdc
    net.load.loc[net.load.bus==1,'p_mw']+=Pdc
    net.ext_grid.at[0,'bus']=slack_bus; net.ext_grid.at[0,'vm_pu']=1.0
    net.gen['p_mw']=0.0; net.sgen['p_mw']=0.0
    net.gen['vm_pu']=1.0
    for _,u in UNITS.iterrows():
        p=u.p_max_mw*tot/PT; k,i=u.gen_id.rsplit('_',1); i=int(i)
        if k=='gen': net.gen.at[i,'p_mw']=p
        elif k=='sgen': net.sgen.at[i,'p_mw']=p
        else: pp.create_sgen(net,bus=int(u.bus),p_mw=p)
    pp.rundcpp(net); return net
a=make(0.0,12); b=make(0.0,23); c=make(0.0,19)
d=max(abs(a.res_line.p_from_mw-b.res_line.p_from_mw).max(), abs(a.res_line.p_from_mw-c.res_line.p_from_mw).max())
print('max line flow diff across slack choice', d)
print('slack MW', a.res_ext_grid.p_mw.values, b.res_ext_grid.p_mw.values)
print('trafo diff', abs(a.res_trafo.p_hv_mw-b.res_trafo.p_hv_mw).max())
