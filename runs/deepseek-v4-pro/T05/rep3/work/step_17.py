import pandas as pd, numpy as np, pandapower as pp
from pandapower import rundcpp
import networkx as nx

gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
Pmax_total = gens.p_max_mw.sum()
net0 = pp.from_json('network.json')
Pload_total = net0.load.p_mw.sum()
load_by_bus = net0.load.groupby('bus')['p_mw'].sum().to_dict()
branch_ids = list(limits.branch_id)
def bti(bid):
    typ,idx=bid.split('_'); return typ,int(idx)
# graph connectivity
Gbase=nx.Graph(); Gbase.add_nodes_from(net0.bus.index)
for _,r in net0.line.iterrows():
    if r.in_service: Gbase.add_edge(int(r.from_bus),int(r.to_bus))
for _,r in net0.trafo.iterrows():
    if r.in_service: Gbase.add_edge(int(r.hv_bus),int(r.lv_bus))
disconnecting=set()
for bid in branch_ids:
    typ,idx=bti(bid); G=Gbase.copy()
    if typ=='line': r=net0.line.loc[idx]; u=int(r.from_bus); v=int(r.to_bus)
    else: r=net0.trafo.loc[idx]; u=int(r.hv_bus); v=int(r.lv_bus)
    if G.has_edge(u,v): G.remove_edge(u,v)
    if not nx.is_connected(G): disconnecting.add(bid)

def build_net(Pdc):
    net=pp.from_json('network.json')
    net.load.drop(net.load.index, inplace=True); net.gen.drop(net.gen.index,inplace=True); net.sgen.drop(net.sgen.index,inplace=True)
    for b,p in load_by_bus.items():
        val=p+(Pdc if b==2 else 0)
        if val!=0: pp.create_load(net,b,p_mw=val,q_mvar=0,name=f'load_{b}')
    totalP=Pload_total+Pdc
    for _,g in gens.iterrows():
        pg=g.p_max_mw*totalP/Pmax_total
        if pg!=0: pp.create_gen(net,int(g.bus),p_mw=pg,vm_pu=1.02,name=str(g.gen_id))
    return net

def get_flows(net):
    rundcpp(net)
    return net.res_line.p_from_mw.values.copy(), net.res_trafo.p_hv_mw.values.copy()

def collect_flows(Pdc):
    net=build_net(Pdc)
    lf,tf=get_flows(net)
    out = []
    # normal
    for i,f in enumerate(lf):
        bid=f'line_{i}'; lim=limits.loc[limits.branch_id==bid,'normal_mw'].values[0]
        out.append(('normal',bid,None,float(f),float(lim)))
    for i,f in enumerate(tf):
        bid=f'trafo_{i}'; lim=limits.loc[limits.branch_id==bid,'normal_mw'].values[0]
        out.append(('normal',bid,None,float(f),float(lim)))
    for out_b in branch_ids:
        if out_b in disconnecting: continue
        typ,idx=bti(out_b)
        if typ=='line': net.line.loc[idx,'in_service']=False
        else: net.trafo.loc[idx,'in_service']=False
        lf,tf=get_flows(net)
        if typ=='line': net.line.loc[idx,'in_service']=True
        else: net.trafo.loc[idx,'in_service']=True
        for i,f in enumerate(lf):
            bid=f'line_{i}'
            if bid==out_b: continue
            lim=limits.loc[limits.branch_id==bid,'emergency_mw'].values[0]
            out.append(('n-1',bid,out_b,float(f),float(lim)))
        for i,f in enumerate(tf):
            bid=f'trafo_{i}'
            if bid==out_b: continue
            lim=limits.loc[limits.branch_id==bid,'emergency_mw'].values[0]
            out.append(('n-1',bid,out_b,float(f),float(lim)))
    return out

F0 = collect_flows(0.0)
F1 = collect_flows(100.0)
# Build constraints with c
cons=[]
for (case,bid,out,f0,lim), (_,_,_,f1,_) in zip(F0,F1):
    c=(f1-f0)/100.0
    cons.append((case,bid,out,f0,c,lim))
# Feasible Pdc intervals for each constraint; compute upper bound. For |f0+c p| <= lim.
Pmax_candidates=[]
intervals=[]
for case,bid,out,f0,c,lim in cons:
    if abs(c)<1e-12:
        if abs(f0) <= lim + 1e-9:
            upper = np.inf
        else:
            upper = -np.inf
    else:
        lo_ineq = (-lim - f0)/c
        hi_ineq = (lim - f0)/c
        lower = min(lo_ineq, hi_ineq)
        upper = max(lo_ineq, hi_ineq)
    intervals.append((case,bid,out,f0,c,lim,lower,upper))
    Pmax_candidates.append(upper)
# global max = min upper (positive) also lower bounds <=0? We'll check lower<=0.
global_max = min([u for u in Pmax_candidates if np.isfinite(u) and u>=0])
print('global max by affine method:', global_max)
# Now ratio at global max
active=[]
near=[]
for case,bid,out,f0,c,lim,lower,upper in intervals:
    flow=f0+c*global_max
    ratio=abs(flow)/lim
    if ratio>=0.999:
        active.append((case,bid,out,flow,lim,ratio))
    if ratio>=0.99:
        near.append((case,bid,out,flow,lim,ratio,upper))
print('constraints ratio>=0.999 at global_max:')
for r in active:
    print(r)
print('\nconstraints ratio>=0.99:')
for r in sorted(near, key=lambda x:-x[6]):
    print(r)
print('generation ratio', (Pload_total+global_max)/Pmax_total)
# Check upper bounds equal global max
print('\nconstraints with upper bound close to global max (binding):')
for case,bid,out,f0,c,lim,lower,upper in intervals:
    if abs(upper-global_max)<1e-6:
        print(case,bid,out,'f0',f0,'c',c,'lim',lim,'flow at max', f0+c*global_max)
