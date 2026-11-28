import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json, time

net0=pp.from_json('network.json')
gen_df=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
Pmax_total=gen_df.p_max_mw.sum()
bg_load=net0.load.p_mw.sum()
bus_gen_max=gen_df.groupby('bus')['p_max_mw'].sum().to_dict()

def build_net(Pdc):
    net=pp.from_json('network.json')
    net.gen.in_service=False
    net.sgen.in_service=False
    net.load.in_service=True
    if Pdc!=0:
        pp.create_load(net, 1, p_mw=float(Pdc), q_mvar=0, name='dc')
    alpha=(bg_load+float(Pdc))/Pmax_total
    for bus,pmax in bus_gen_max.items():
        pp.create_sgen(net, int(bus), p_mw=float(pmax*alpha), q_mvar=0, name=f'unit_bus{bus}')
    return net

def flows(net):
    return np.concatenate([net.res_line.p_from_mw.values.astype(float), net.res_trafo.p_hv_mw.values.astype(float)])

def connected_without(net,k):
    G=nx.Graph(); G.add_nodes_from(net.bus.index.tolist())
    for idx,row in net.line.iterrows():
        if int(row.in_service) and idx!=(k if k<len(net.line) else -1):
            G.add_edge(int(row.from_bus),int(row.to_bus))
    for idx,row in net.trafo.iterrows():
        if int(row.in_service) and (idx+len(net.line))!=k:
            G.add_edge(int(row.hv_bus),int(row.lv_bus))
    return nx.is_connected(G)

Pdc=144.898070109983
# base
net=build_net(Pdc); pp.rundcpp(net,check_connectivity=False); f=flows(net)
print('Pdc',Pdc)
print('base max violations normal:')
for j,row in limits.iterrows():
    lim=row.normal_mw
    if abs(abs(f[j])-lim)<0.01 or abs(f[j])>lim+1e-7:
        print(row.branch_id,'flow',f[j],'lim',lim,'ratio',abs(f[j])/lim)
print('base all ratio max',max(abs(f)/limits.normal_mw))
# N-1 exact checks
bad=[]
for k,row in limits.iterrows():
    net=build_net(Pdc)
    if not connected_without(net,k):
        continue
    if k<len(net.line): net.line.at[k,'in_service']=False
    else: net.trafo.at[k-len(net.line),'in_service']=False
    pp.rundcpp(net,check_connectivity=False)
    f=flows(net)
    for j,lr in limits.iterrows():
        if j==k: continue
        if abs(f[j])>lr.emergency_mw+1e-7:
            bad.append((row.branch_id,lr.branch_id,f[j],lr.emergency_mw))
print('bad count',len(bad))
if bad: print(bad[:10])
# print near binding
print('N-1 near/over emergency (ratio>0.9999):')
for k,row in limits.iterrows():
    net=build_net(Pdc)
    if not connected_without(net,k): continue
    if k<len(net.line): net.line.at[k,'in_service']=False
    else: net.trafo.at[k-len(net.line),'in_service']=False
    pp.rundcpp(net,check_connectivity=False)
    f=flows(net)
    for j,lr in limits.iterrows():
        if j==k: continue
        ratio=abs(f[j])/lr.emergency_mw
        if ratio>0.9999:
            print('outage',row.branch_id,'branch',lr.branch_id,'flow',f[j],'lim',lr.emergency_mw,'ratio',ratio)
