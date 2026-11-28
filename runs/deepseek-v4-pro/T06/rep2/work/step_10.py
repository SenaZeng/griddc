import pandapower as pp
import pandas as pd
import numpy as np
import networkx as nx
import warnings, time
warnings.filterwarnings('ignore')

limits = pd.read_csv('limits.csv')
gens = pd.read_csv('generators.csv')
h = 1.0
Pmax_sum = gens.p_max_mw.sum()
limits.loc[limits.branch_id=='line_17', 'normal_mw'] = 460.121
limits.loc[limits.branch_id=='line_17', 'emergency_mw'] = 552.145
line_ids = [f'line_{i}' for i in range(33)]
trafo_ids = [f'trafo_{i}' for i in range(5)]

def prepare_net(x):
    net = pp.from_json('network.json')
    net.load.p_mw = net.load.p_mw * h
    net.load.q_mvar = net.load.q_mvar * h
    P_bg = net.load.p_mw.sum()
    total_load = P_bg + x
    factor = total_load / Pmax_sum
    for i in range(10):
        net.gen.at[i, 'p_mw'] = gens.loc[i, 'p_max_mw'] * factor
    for i in range(22):
        net.sgen.at[i, 'p_mw'] = gens.loc[10+i, 'p_max_mw'] * factor
        net.sgen.at[i, 'q_mvar'] = 0.0
    ext_p = gens.loc[32, 'p_max_mw'] * factor
    vm = net.ext_grid.vm_pu.iloc[0]
    pp.create_gen(net, bus=int(gens.loc[32,'bus']), p_mw=ext_p, min_p_mw=0.0, max_p_mw=float(gens.loc[32,'p_max_mw']), name='ext_as_gen', in_service=True, vm_pu=vm)
    pp.create_load(net, bus=13, p_mw=x, q_mvar=0.0, name='dc')
    return net

def run_dc(net):
    pp.rundcpp(net, trafo_model='t')
    return net.res_line.p_from_mw.values.copy(), np.maximum(net.res_trafo.p_hv_mw.abs().values, net.res_trafo.p_lv_mw.abs().values)

def check(x, verbose=False):
    net = prepare_net(x)
    line_flows, trafo_flows = run_dc(net)
    worst=0; worst_branch=''
    for i,bid in enumerate(line_ids):
        lim=limits.loc[limits.branch_id==bid,'normal_mw'].values[0]
        flow=abs(line_flows[i])
        if flow>lim+1e-7:
            if flow-lim>worst: worst=flow-lim; worst_branch=bid
    for j,bid in enumerate(trafo_ids):
        lim=limits.loc[limits.branch_id==bid,'normal_mw'].values[0]
        flow=trafo_flows[j]
        if flow>lim+1e-7:
            if flow-lim>worst: worst=flow-lim; worst_branch=bid
    if verbose:
        print('normal worst', worst, worst_branch, 'slack', net.res_ext_grid.p_mw.values)
    if worst>1e-6:
        return False, worst, worst_branch, 'normal'
    all_buses=list(range(len(net.bus)))
    edges=[]
    for i in range(len(net.line)):
        if net.line.in_service.iloc[i]:
            edges.append((int(net.line.from_bus.iloc[i]), int(net.line.to_bus.iloc[i]), ('line',i)))
    for j in range(len(net.trafo)):
        if net.trafo.in_service.iloc[j]:
            edges.append((int(net.trafo.hv_bus.iloc[j]), int(net.trafo.lv_bus.iloc[j]), ('trafo',j)))
    G_all=nx.Graph(); G_all.add_nodes_from(all_buses); G_all.add_edges_from([(u,v) for u,v,k in edges])
    # Precompute connected check more robust using multigraph? We'll do per branch with edge count logic.
    # For simple graph, removing edge may remove parallel incorrectly. Use nx.MultiGraph?
    MG=nx.MultiGraph(); MG.add_nodes_from(all_buses)
    for u,v,k in edges: MG.add_edge(u,v,key=k)
    for i in range(len(net.line)):
        bid=line_ids[i]
        G=MG.copy()
        u=int(net.line.from_bus.iloc[i]); v=int(net.line.to_bus.iloc[i])
        # remove one edge with key ('line',i)
        if G.has_edge(u,v,key=('line',i)):
            G.remove_edge(u,v,key=('line',i))
        if not nx.is_connected(G):
            continue
        net.line.at[i,'in_service']=False
        try:
            pp.rundcpp(net, trafo_model='t')
            lf=net.res_line.p_from_mw.values.copy()
            tf=np.maximum(net.res_trafo.p_hv_mw.abs().values, net.res_trafo.p_lv_mw.abs().values)
        finally:
            net.line.at[i,'in_service']=True
        for k,b in enumerate(line_ids):
            if k==i: continue
            lim=limits.loc[limits.branch_id==b,'emergency_mw'].values[0]
            flow=abs(lf[k]) if np.isfinite(lf[k]) else 0
            if flow>lim+1e-7:
                if verbose: print('N-1 line outage',bid,'viol',b,flow,lim)
                return False, flow-lim, b, f'N-1 outage {bid}'
        for k,b in enumerate(trafo_ids):
            lim=limits.loc[limits.branch_id==b,'emergency_mw'].values[0]
            flow=tf[k] if np.isfinite(tf[k]) else 0
            if flow>lim+1e-7:
                if verbose: print('N-1 line outage',bid,'viol trafo',b,flow,lim)
                return False, flow-lim, b, f'N-1 outage {bid}'
    for j in range(len(net.trafo)):
        bid=trafo_ids[j]
        G=MG.copy()
        u=int(net.trafo.hv_bus.iloc[j]); v=int(net.trafo.lv_bus.iloc[j])
        if G.has_edge(u,v,key=('trafo',j)):
            G.remove_edge(u,v,key=('trafo',j))
        if not nx.is_connected(G):
            continue
        net.trafo.at[j,'in_service']=False
        try:
            pp.rundcpp(net, trafo_model='t')
            lf=net.res_line.p_from_mw.values.copy()
            tf=np.maximum(net.res_trafo.p_hv_mw.abs().values, net.res_trafo.p_lv_mw.abs().values)
        finally:
            net.trafo.at[j,'in_service']=True
        for k,b in enumerate(line_ids):
            lim=limits.loc[limits.branch_id==b,'emergency_mw'].values[0]
            flow=abs(lf[k]) if np.isfinite(lf[k]) else 0
            if flow>lim+1e-7:
                if verbose: print('N-1 line outage',bid,'viol',b,flow,lim)
                return False, flow-lim, b, f'N-1 outage {bid}'
        for k,b in enumerate(trafo_ids):
            if k==j: continue
            lim=limits.loc[limits.branch_id==b,'emergency_mw'].values[0]
            flow=tf[k] if np.isfinite(tf[k]) else 0
            if flow>lim+1e-7:
                if verbose: print('N-1 trafo outage',bid,'viol trafo',b,flow,lim)
                return False, flow-lim, b, f'N-1 outage {bid}'
    return True, 0, '', ''

t=time.time()
for x in [0, 100, 200, 300, 400, 500]:
    ok,worst,branch,where = check(x, verbose=True)
    print('x',x,'ok',ok,'worst',worst,'branch',branch,'where',where,'elapsed',time.time()-t)
