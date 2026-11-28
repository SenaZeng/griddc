import pandapower as pp, pandas as pd, numpy as np, networkx as nx
net0=pp.from_json('network.json'); gen_df=pd.read_csv('generators.csv'); limits=pd.read_csv('limits.csv')
Pmax=gen_df.p_max_mw.sum(); bg=net0.load.p_mw.sum(); bus_gen=gen_df.groupby('bus')['p_max_mw'].sum().to_dict()
def build(P):
    net=pp.from_json('network.json'); net.gen.in_service=False; net.sgen.in_service=False; net.load.in_service=True
    if P: pp.create_load(net,1,p_mw=float(P),q_mvar=0)
    alpha=(bg+P)/Pmax
    for b,pm in bus_gen.items(): pp.create_sgen(net,int(b),p_mw=float(pm*alpha),q_mvar=0)
    return net
def conn(net,k):
    G=nx.Graph(); G.add_nodes_from(net.bus.index)
    for i,r in net.line.iterrows():
        if int(r.in_service) and i!=(k if k<len(net.line) else -1): G.add_edge(int(r.from_bus),int(r.to_bus))
    for i,r in net.trafo.iterrows():
        if int(r.in_service) and (i+len(net.line))!=k: G.add_edge(int(r.hv_bus),int(r.lv_bus))
    return nx.is_connected(G)
def line0_outage_line8(P):
    net=build(P); net.line.at[8,'in_service']=False; pp.rundcpp(net,check_connectivity=False); return net.res_line.p_from_mw[0]
for P in [144.898070109983, 144.898070110070]:
    print(P, line0_outage_line8(P), 'limit', limits.emergency_mw[0], 'diff', line0_outage_line8(P)-limits.emergency_mw[0])
