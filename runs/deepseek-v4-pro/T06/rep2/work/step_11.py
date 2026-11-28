import pandapower as pp
import pandas as pd
import numpy as np
import networkx as nx
import warnings, time, json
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
    total_load = net.load.p_mw.sum() + x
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
    return (net.res_line.p_from_mw.values.copy(),
            np.maximum(net.res_trafo.p_hv_mw.abs().values, net.res_trafo.p_lv_mw.abs().values))

def build_graph(net):
    all_buses=list(range(len(net.bus)))
    MG=nx.MultiGraph(); MG.add_nodes_from(all_buses)
    for i in range(len(net.line)):
        if net.line.in_service.iloc[i]:
            MG.add_edge(int(net.line.from_bus.iloc[i]), int(net.line.to_bus.iloc[i]), key=('line',i))
    for j in range(len(net.trafo)):
        if net.trafo.in_service.iloc[j]:
            MG.add_edge(int(net.trafo.hv_bus.iloc[j]), int(net.trafo.lv_bus.iloc[j]), key=('trafo',j))
    return MG

def check(x, details=False):
    net = prepare_net(x)
    line_flows, trafo_flows = run_dc(net)
    worst=0; worst_branch=''; worst_where=''
    for i,bid in enumerate(line_ids):
        lim=limits.loc[limits.branch_id==bid,'normal_mw'].values[0]
        flow=abs(line_flows[i])
        if flow>lim+1e-7 and flow-lim>worst:
            worst=flow-lim; worst_branch=bid; worst_where='normal'
    for j,bid in enumerate(trafo_ids):
        lim=limits.loc[limits.branch_id==bid,'normal_mw'].values[0]
        flow=trafo_flows[j]
        if flow>lim+1e-7 and flow-lim>worst:
            worst=flow-lim; worst_branch=bid; worst_where='normal'
    if worst>1e-6:
        return (False, worst, worst_branch, worst_where) if not details else (False, worst, worst_branch, worst_where, line_flows, trafo_flows)
    MG=build_graph(net)
    # line outages
    for i in range(len(net.line)):
        bid=line_ids[i]
        u=int(net.line.from_bus.iloc[i]); v=int(net.line.to_bus.iloc[i])
        G=MG.copy()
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
                where=f'N-1 outage {bid}'
                if details: print('VIOL',where,'branch',b,'flow',flow,'lim',lim)
                return False, flow-lim, b, where
        for k,b in enumerate(trafo_ids):
            lim=limits.loc[limits.branch_id==b,'emergency_mw'].values[0]
            flow=tf[k] if np.isfinite(tf[k]) else 0
            if flow>lim+1e-7:
                where=f'N-1 outage {bid}'
                if details: print('VIOL',where,'trafo',b,'flow',flow,'lim',lim)
                return False, flow-lim, b, where
    # trafo outages
    for j in range(len(net.trafo)):
        bid=trafo_ids[j]
        u=int(net.trafo.hv_bus.iloc[j]); v=int(net.trafo.lv_bus.iloc[j])
        G=MG.copy()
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
                where=f'N-1 outage {bid}'
                if details: print('VIOL',where,'branch',b,'flow',flow,'lim',lim)
                return False, flow-lim, b, where
        for k,b in enumerate(trafo_ids):
            if k==j: continue
            lim=limits.loc[limits.branch_id==b,'emergency_mw'].values[0]
            flow=tf[k] if np.isfinite(tf[k]) else 0
            if flow>lim+1e-7:
                where=f'N-1 outage {bid}'
                if details: print('VIOL',where,'trafo',b,'flow',flow,'lim',lim)
                return False, flow-lim, b, where
    return True, 0, '', ''

# sanity
for x in [0, 100, 200]:
    ok,worst,b,where=check(x)
    print('sanity',x,ok,worst,b,where)

lo=0.0; hi=300.0
# ensure hi infeasible
print('check hi', check(hi)[0])
start=time.time()
for it in range(60):
    mid=(lo+hi)/2
    ok,worst,b,where=check(mid)
    print('it',it,'mid',mid,'ok',ok,'worst',worst,'b',b,'where',where)
    if ok:
        lo=mid
    else:
        hi=mid
    if hi-lo<1e-7:
        break
print('RESULT', lo, hi, 'elapsed', time.time()-start)
