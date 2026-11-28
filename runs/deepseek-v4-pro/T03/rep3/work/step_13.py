import pandapower as pp, pandas as pd, numpy as np, networkx as nx
net0=pp.from_json('network.json'); gen_df=pd.read_csv('generators.csv'); limits=pd.read_csv('limits.csv')
Pmax=gen_df.p_max_mw.sum(); bg=net0.load.p_mw.sum(); bus_gen=gen_df.groupby('bus')['p_max_mw'].sum().to_dict()

def build1(Pdc):
    net=pp.from_json('network.json'); net.gen.in_service=False; net.sgen.in_service=False; net.load.in_service=True
    # keep original ext_grid
    if Pdc: pp.create_load(net,1,p_mw=float(Pdc),q_mvar=0)
    alpha=(bg+Pdc)/Pmax
    for b,pm in bus_gen.items(): pp.create_sgen(net,int(b),p_mw=float(pm*alpha),q_mvar=0)
    return net

def build2(Pdc):
    net=pp.from_json('network.json'); net.gen.in_service=False; net.sgen.in_service=False; net.load.in_service=True
    # deactivate original ext_grid, create new slack at bus 0
    net.ext_grid.in_service=False
    pp.create_ext_grid(net, 0, vm_pu=1.0, va_degree=0, name='slack', in_service=True, max_p_mw=9999, min_p_mw=-9999, max_q_mvar=9999, min_q_mvar=-9999)
    if Pdc: pp.create_load(net,1,p_mw=float(Pdc),q_mvar=0)
    alpha=(bg+Pdc)/Pmax
    for b,pm in bus_gen.items(): pp.create_sgen(net,int(b),p_mw=float(pm*alpha),q_mvar=0)
    return net

def flows(net):
    pp.rundcpp(net,check_connectivity=False)
    return np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
f1=flows(build1(145)); f2=flows(build2(145))
print('max diff',np.max(np.abs(f1-f2)))
print('ext p build1',build1(145).res_ext_grid.p_mw.values if False else '')
# Actually print with run
n1=build1(145); pp.rundcpp(n1,check_connectivity=False)
n2=build2(145); pp.rundcpp(n2,check_connectivity=False)
print('ext p1',n1.res_ext_grid.p_mw.values,'ext p2',n2.res_ext_grid.p_mw.values)
print('flow line0 base',n1.res_line.p_from_mw[0],n2.res_line.p_from_mw[0])
