import pandapower as pp, pandas as pd, numpy as np
UNITS=pd.read_csv('generators.csv'); L0=pp.from_json('network.json').load.p_mw.sum(); PT=UNITS.p_max_mw.sum()
def make(Pdc, slack_bus):
    net=pp.from_json('network.json'); tot=L0+Pdc
    net.load.loc[net.load.bus==1,'p_mw']+=Pdc
    net.ext_grid.at[0,'bus']=slack_bus
    net.gen['p_mw']=0.0; net.sgen['p_mw']=0.0
    for _,u in UNITS.iterrows():
        p=u.p_max_mw*tot/PT; k,i=u.gen_id.rsplit('_',1); i=int(i)
        if k=='gen': net.gen.at[i,'p_mw']=p
        elif k=='sgen': net.sgen.at[i,'p_mw']=p
        else: pp.create_sgen(net,bus=int(u.bus),p_mw=p)
    pp.rundcpp(net); return net
a=make(0.0,12); b=make(0.0,0); c=make(0.0,17)
for i in a.line.index:
    print(i, round(a.res_line.at[i,'p_from_mw'],4), round(b.res_line.at[i,'p_from_mw'],4), round(c.res_line.at[i,'p_from_mw'],4))
print('slack a,b,c', a.res_ext_grid.p_mw.values, b.res_ext_grid.p_mw.values, c.res_ext_grid.p_mw.values)
