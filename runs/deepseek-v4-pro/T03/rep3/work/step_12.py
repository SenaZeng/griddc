import pandapower as pp, pandas as pd, numpy as np, networkx as nx

net0=pp.from_json('network.json'); gen_df=pd.read_csv('generators.csv'); limits=pd.read_csv('limits.csv')
Pmax=gen_df.p_max_mw.sum(); bg=net0.load.p_mw.sum(); bus_gen=gen_df.groupby('bus')['p_max_mw'].sum().to_dict()
def build(P):
    net=pp.from_json('network.json'); net.gen.in_service=False; net.sgen.in_service=False; net.load.in_service=True
    if P: pp.create_load(net,1,p_mw=float(P),q_mvar=0)
    alpha=(bg+float(P))/Pmax
    for b,pm in bus_gen.items(): pp.create_sgen(net,int(b),p_mw=float(pm*alpha),q_mvar=0)
    return net
def conn(net,k):
    G=nx.Graph(); G.add_nodes_from(net.bus.index)
    for i,r in net.line.iterrows():
        if int(r.in_service) and i!=(k if k<len(net.line) else -1): G.add_edge(int(r.from_bus),int(r.to_bus))
    for i,r in net.trafo.iterrows():
        if int(r.in_service) and (i+len(net.line))!=k: G.add_edge(int(r.hv_bus),int(r.lv_bus))
    return nx.is_connected(G)
def check(P):
    net=build(P); pp.rundcpp(net,check_connectivity=False); f=np.concatenate([net.res_line.p_from_mw.values,net.res_trafo.p_hv_mw.values])
    viol=[]
    for j,r in limits.iterrows():
        if abs(f[j])>r.normal_mw+1e-6: viol.append(('base',r.branch_id,f[j],r.normal_mw))
    for k,r in limits.iterrows():
        net=build(P)
        if not conn(net,k): continue
        if k<len(net.line): net.line.at[k,'in_service']=False
        else: net.trafo.at[k-len(net.line),'in_service']=False
        pp.rundcpp(net,check_connectivity=False); f=np.concatenate([net.res_line.p_from_mw.values,net.res_trafo.p_hv_mw.values])
        for j,lr in limits.iterrows():
            if j==k: continue
            if abs(f[j])>lr.emergency_mw+1e-6: viol.append((r.branch_id,lr.branch_id,f[j],lr.emergency_mw))
    return viol
for P in [144.898,144.898070109983,144.8981]:
    v=check(P)
    print(P, 'viol count',len(v))
    if v: print(v[:3])
