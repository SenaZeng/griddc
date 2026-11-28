import pandapower as pp, pandas as pd, numpy as np, networkx as nx, warnings, time
warnings.filterwarnings('ignore')
limits = pd.read_csv('limits.csv')
gens = pd.read_csv('generators.csv')
Pmax_sum=gens.p_max_mw.sum()
limits.loc[limits.branch_id=='line_17','normal_mw']=460.121
limits.loc[limits.branch_id=='line_17','emergency_mw']=552.145
line_ids=[f'line_{i}' for i in range(33)]
trafo_ids=[f'trafo_{i}' for i in range(5)]

def prepare_net(x):
    net=pp.from_json('network.json')
    net.load.p_mw=net.load.p_mw
    factor=(net.load.p_mw.sum()+x)/Pmax_sum
    for i in range(10): net.gen.at[i,'p_mw']=gens.loc[i,'p_max_mw']*factor
    for i in range(22):
        net.sgen.at[i,'p_mw']=gens.loc[10+i,'p_max_mw']*factor
        net.sgen.at[i,'q_mvar']=0.0
    pp.create_gen(net,bus=12,p_mw=gens.loc[32,'p_max_mw']*factor,min_p_mw=0,max_p_mw=197,name='ext_as_gen',vm_pu=net.ext_grid.vm_pu.iloc[0])
    pp.create_load(net,bus=13,p_mw=x,q_mvar=0,name='dc')
    return net

def run_dc(net):
    pp.rundcpp(net, trafo_model='t')
    lf=net.res_line.p_from_mw.values.copy()
    tf=np.maximum(net.res_trafo.p_hv_mw.abs().values, net.res_trafo.p_lv_mw.abs().values)
    return lf, tf

def build_MG(net):
    MG=nx.MultiGraph(); MG.add_nodes_from(range(len(net.bus)))
    for i in range(len(net.line)):
        if net.line.in_service.iloc[i]:
            MG.add_edge(int(net.line.from_bus.iloc[i]), int(net.line.to_bus.iloc[i]), key=('line',i))
    for j in range(len(net.trafo)):
        if net.trafo.in_service.iloc[j]:
            MG.add_edge(int(net.trafo.hv_bus.iloc[j]), int(net.trafo.lv_bus.iloc[j]), key=('trafo',j))
    return MG

x=257.410260848701
net=prepare_net(x)
lf,tf=run_dc(net)
print('Normal margins < 50:')
for i,bid in enumerate(line_ids):
    lim=limits.loc[limits.branch_id==bid,'normal_mw'].values[0]
    flow=abs(lf[i]); margin=lim-flow
    if margin<50: print(bid,'margin',margin,'flow',flow,'lim',lim)
for j,bid in enumerate(trafo_ids):
    lim=limits.loc[limits.branch_id==bid,'normal_mw'].values[0]
    flow=tf[j]; margin=lim-flow
    if margin<50: print(bid,'margin',margin,'flow',flow,'lim',lim)

MG=build_MG(net)
min_margin=999; where=''
# N-1 line outages
for i in range(len(net.line)):
    bid=line_ids[i]; u=int(net.line.from_bus.iloc[i]); v=int(net.line.to_bus.iloc[i])
    G=MG.copy()
    if G.has_edge(u,v,key=('line',i)): G.remove_edge(u,v,key=('line',i))
    if not nx.is_connected(G): continue
    net.line.at[i,'in_service']=False
    pp.rundcpp(net, trafo_model='t')
    lf2=net.res_line.p_from_mw.values.copy()
    tf2=np.maximum(net.res_trafo.p_hv_mw.abs().values, net.res_trafo.p_lv_mw.abs().values)
    net.line.at[i,'in_service']=True
    for k,b in enumerate(line_ids):
        if k==i: continue
        lim=limits.loc[limits.branch_id==b,'emergency_mw'].values[0]
        flow=abs(lf2[k]) if np.isfinite(lf2[k]) else 0
        margin=lim-flow
        if margin<min_margin:
            min_margin=margin; where=f'out {bid} check {b}'
    for k,b in enumerate(trafo_ids):
        lim=limits.loc[limits.branch_id==b,'emergency_mw'].values[0]
        flow=tf2[k] if np.isfinite(tf2[k]) else 0
        margin=lim-flow
        if margin<min_margin:
            min_margin=margin; where=f'out {bid} check {b}'
# N-1 trafo outages
for j in range(len(net.trafo)):
    bid=trafo_ids[j]; u=int(net.trafo.hv_bus.iloc[j]); v=int(net.trafo.lv_bus.iloc[j])
    G=MG.copy()
    if G.has_edge(u,v,key=('trafo',j)): G.remove_edge(u,v,key=('trafo',j))
    if not nx.is_connected(G): continue
    net.trafo.at[j,'in_service']=False
    pp.rundcpp(net, trafo_model='t')
    lf2=net.res_line.p_from_mw.values.copy()
    tf2=np.maximum(net.res_trafo.p_hv_mw.abs().values, net.res_trafo.p_lv_mw.abs().values)
    net.trafo.at[j,'in_service']=True
    for k,b in enumerate(line_ids):
        lim=limits.loc[limits.branch_id==b,'emergency_mw'].values[0]
        flow=abs(lf2[k]) if np.isfinite(lf2[k]) else 0
        margin=lim-flow
        if margin<min_margin:
            min_margin=margin; where=f'out {bid} check {b}'
    for k,b in enumerate(trafo_ids):
        if k==j: continue
        lim=limits.loc[limits.branch_id==b,'emergency_mw'].values[0]
        flow=tf2[k] if np.isfinite(tf2[k]) else 0
        margin=lim-flow
        if margin<min_margin:
            min_margin=margin; where=f'out {bid} check {b}'
print('N-1 min margin', min_margin, where)
