import pandapower as pp, pandas as pd, numpy as np, networkx as nx

net0=pp.from_json('network.json')
gen_df=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
Pmax_total=gen_df.p_max_mw.sum(); bg_load=net0.load.p_mw.sum()
bus_gen_max=gen_df.groupby('bus')['p_max_mw'].sum().to_dict()
def build_net(Pdc):
    net=pp.from_json('network.json'); net.gen.in_service=False; net.sgen.in_service=False; net.load.in_service=True
    if Pdc!=0: pp.create_load(net,1,p_mw=float(Pdc),q_mvar=0)
    alpha=(bg_load+float(Pdc))/Pmax_total
    for bus,pmax in bus_gen_max.items(): pp.create_sgen(net,int(bus),p_mw=float(pmax*alpha),q_mvar=0)
    return net
def flows(net): return np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
k=8 # line_8 outage
vals=[]
for Pdc in [0,1]:
    net=build_net(Pdc); net.line.at[k,'in_service']=False; pp.rundcpp(net,check_connectivity=False); f=flows(net); vals.append(f)
F0=vals[0][0]; S=vals[1][0]-vals[0][0]
print('line_0 F0,S',F0,S,'limit',limits.emergency_mw[0],'upper',(limits.emergency_mw[0]-F0)/S)
# Actually if S positive. print S sign.
# Try more precise with Pdc=0 and 1000? But generation factor large maybe still feasible? just numeric
for Pdc in [0,100]:
    net=build_net(Pdc); net.line.at[k,'in_service']=False; pp.rundcpp(net,check_connectivity=False); f=flows(net); print('Pdc',Pdc,'line0',f[0])
