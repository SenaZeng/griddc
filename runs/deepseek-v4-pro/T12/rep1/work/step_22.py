import pandapower as pp, pandas as pd, numpy as np, copy, warnings
warnings.filterwarnings('ignore')
net0=pp.from_json('network.json')
gens=pd.read_csv('generators.csv')
load0=net0.load.groupby('bus')['p_mw'].sum(); S=gens.p_max_mw.sum()
ext_vm=float(net0.ext_grid.loc[0,'vm_pu'])
def run_exclude(exclude,h,q):
    net=copy.deepcopy(net0)
    net.ext_grid.loc[:,'max_p_mw']=1e9; net.ext_grid.loc[:,'min_p_mw']=-1e9
    typ,idx=exclude
    if typ=='line': net.line.loc[idx,'in_service']=False
    else: net.trafo.loc[idx,'in_service']=False
    total=h*load0.sum()+q
    net.load.drop(net.load.index,inplace=True); net.sgen.drop(net.sgen.index,inplace=True); net.gen.drop(net.gen.index,inplace=True)
    for b,p in load0.items():
        if p: pp.create_load(net,bus=int(b),p_mw=float(p)*h,controllable=False)
    if q: pp.create_load(net,bus=7,p_mw=q,controllable=False)
    gb=gens.groupby('bus')['p_max_mw'].sum()
    for b,pmax in gb.items():
        pg=pmax*total/S
        if pg: pp.create_gen(net,bus=int(b),p_mw=float(pg),vm_pu=ext_vm if b==12 else 1.0,controllable=False)
    pp.rundcpp(net,check_connectivity=False,init='flat')
    return net
# hour 9 h=0.8835, q=156.96140532173908, outage line_11
net=run_exclude(('line',11),0.8835,156.96140532173908)
print('line10 flow',net.res_line.loc[10,'p_from_mw'],'limit emerg',184.137)
print('abs',abs(net.res_line.loc[10,'p_from_mw']))
print('slack',net.res_ext_grid.p_mw.sum())
# Also normal line? no
