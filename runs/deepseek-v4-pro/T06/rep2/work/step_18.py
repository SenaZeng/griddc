import pandapower as pp, pandas as pd, numpy as np, networkx as nx, warnings
warnings.filterwarnings('ignore')
limits=pd.read_csv('limits.csv'); gens=pd.read_csv('generators.csv'); Pmax_sum=gens.p_max_mw.sum()
limits.loc[limits.branch_id=='line_17','normal_mw']=460.121
limits.loc[limits.branch_id=='line_17','emergency_mw']=552.145
line_ids=[f'line_{i}' for i in range(33)]; trafo_ids=[f'trafo_{i}' for i in range(5)]

def prep(x):
    net=pp.from_json('network.json')
    factor=(net.load.p_mw.sum()+x)/Pmax_sum
    for i in range(10): net.gen.at[i,'p_mw']=gens.loc[i,'p_max_mw']*factor
    for i in range(22): net.sgen.at[i,'p_mw']=gens.loc[10+i,'p_max_mw']*factor; net.sgen.at[i,'q_mvar']=0
    pp.create_gen(net,bus=12,p_mw=gens.loc[32,'p_max_mw']*factor,min_p_mw=0,max_p_mw=197,name='ext_as_gen',vm_pu=net.ext_grid.vm_pu.iloc[0])
    pp.create_load(net,bus=13,p_mw=x,q_mvar=0,name='dc')
    return net

def run(net):
    pp.rundcpp(net, trafo_model='t')
    return net.res_line.p_from_mw.values.copy(), np.maximum(net.res_trafo.p_hv_mw.abs().values, net.res_trafo.p_lv_mw.abs().values)

def MG(net):
    G=nx.MultiGraph(); G.add_nodes_from(range(len(net.bus)))
    for i in range(len(net.line)):
        if net.line.in_service.iloc[i]: G.add_edge(int(net.line.from_bus.iloc[i]), int(net.line.to_bus.iloc[i]), key=('line',i))
    for j in range(len(net.trafo)):
        if net.trafo.in_service.iloc[j]: G.add_edge(int(net.trafo.hv_bus.iloc[j]), int(net.trafo.lv_bus.iloc[j]), key=('trafo',j))
    return G

def check(x, verbose=False):
    net=prep(x); lf,tf=run(net)
    worst=0; wb=''; ww=''
    for i,b in enumerate(line_ids):
        lim=limits.loc[limits.branch_id==b,'normal_mw'].values[0]; flow=abs(lf[i])
        if flow>lim+1e-7 and flow-lim>worst: worst=flow-lim; wb=b; ww='normal'
    for j,b in enumerate(trafo_ids):
        lim=limits.loc[limits.branch_id==b,'normal_mw'].values[0]; flow=tf[j]
        if flow>lim+1e-7 and flow-lim>worst: worst=flow-lim; wb=b; ww='normal'
    if worst>1e-6: return False, worst, wb, ww
    G=MG(net)
    for i in range(len(net.line)):
        b=line_ids[i]; u=int(net.line.from_bus.iloc[i]); v=int(net.line.to_bus.iloc[i])
        H=G.copy()
        if H.has_edge(u,v,key=('line',i)): H.remove_edge(u,v,key=('line',i))
        if not nx.is_connected(H): continue
        net.line.at[i,'in_service']=False
        pp.rundcpp(net, trafo_model='t')
        lf2=net.res_line.p_from_mw.values.copy(); tf2=np.maximum(net.res_trafo.p_hv_mw.abs().values, net.res_trafo.p_lv_mw.abs().values)
        net.line.at[i,'in_service']=True
        for k,bb in enumerate(line_ids):
            if k==i: continue
            lim=limits.loc[limits.branch_id==bb,'emergency_mw'].values[0]; flow=abs(lf2[k])
            if flow>lim+1e-7:
                return False, flow-lim, bb, f'N-1 out {b}'
        for k,bb in enumerate(trafo_ids):
            lim=limits.loc[limits.branch_id==bb,'emergency_mw'].values[0]; flow=tf2[k]
            if flow>lim+1e-7:
                return False, flow-lim, bb, f'N-1 out {b}'
    for j in range(len(net.trafo)):
        b=trafo_ids[j]; u=int(net.trafo.hv_bus.iloc[j]); v=int(net.trafo.lv_bus.iloc[j])
        H=G.copy()
        if H.has_edge(u,v,key=('trafo',j)): H.remove_edge(u,v,key=('trafo',j))
        if not nx.is_connected(H): continue
        net.trafo.at[j,'in_service']=False
        pp.rundcpp(net, trafo_model='t')
        lf2=net.res_line.p_from_mw.values.copy(); tf2=np.maximum(net.res_trafo.p_hv_mw.abs().values, net.res_trafo.p_lv_mw.abs().values)
        net.trafo.at[j,'in_service']=True
        for k,bb in enumerate(line_ids):
            lim=limits.loc[limits.branch_id==bb,'emergency_mw'].values[0]; flow=abs(lf2[k])
            if flow>lim+1e-7:
                return False, flow-lim, bb, f'N-1 out {b}'
        for k,bb in enumerate(trafo_ids):
            if k==j: continue
            lim=limits.loc[limits.branch_id==bb,'emergency_mw'].values[0]; flow=tf2[k]
            if flow>lim+1e-7:
                return False, flow-lim, bb, f'N-1 out {b}'
    return True, 0, '', ''

x=257.41025
print(check(x, verbose=True))
# slight larger
print(check(x+1e-4))
