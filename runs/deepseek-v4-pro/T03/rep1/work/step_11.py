import pandapower as pp
import pandas as pd
import numpy as np
import networkx as nx
import json, warnings
warnings.filterwarnings('ignore')

gen_df = pd.read_csv('generators.csv')
lim_df = pd.read_csv('limits.csv')
net0 = pp.from_json('network.json')
base_load_total = float(net0.load.p_mw.sum())
total_max = float(gen_df.p_max_mw.sum())

branches=[]
for bid in lim_df.branch_id:
    if bid.startswith('line_'):
        branches.append(('line', int(bid.split('_')[1])))
    else:
        branches.append(('trafo', int(bid.split('_')[1])))

def build_graph(net):
    G=nx.Graph(); G.add_nodes_from(net.bus.index.tolist())
    edges=[]
    for idx,row in net.line.iterrows():
        if row.in_service: edges.append((int(row.from_bus),int(row.to_bus),('line',idx)))
    for idx,row in net.trafo.iterrows():
        if row.in_service: edges.append((int(row.hv_bus),int(row.lv_bus),('trafo',idx)))
    G.add_edges_from((u,v) for u,v,_ in edges)
    return G, edges
G_base, all_edges = build_graph(net0)
removed_conn=[]
for btyp,bidx in branches:
    G=G_base.copy()
    for u,v,e in all_edges:
        if e==(btyp,bidx): G.remove_edge(u,v); break
    removed_conn.append(nx.is_connected(G))

def build_net(x):
    net=pp.from_json('network.json')
    net.gen=net.gen.iloc[0:0].copy(); net.sgen=net.sgen.iloc[0:0].copy(); net.ext_grid=net.ext_grid.iloc[0:0].copy(); net.poly_cost=net.poly_cost.iloc[0:0].copy()
    if x!=0:
        pp.create_load(net,bus=1,p_mw=x,q_mvar=0,name='datacenter')
    total_load=base_load_total+x
    for _,r in gen_df.iterrows():
        pp.create_sgen(net,bus=int(r.bus),p_mw=float(r.p_max_mw)*total_load/total_max,q_mvar=0,name=str(r.gen_id),controllable=False)
    pp.create_ext_grid(net,bus=12,vm_pu=1.0,va_degree=0,min_p_mw=0.0,max_p_mw=0.0,slack_weight=1.0)
    return net

def extract_flows(net):
    flows={}
    for bid,(btyp,bidx) in zip(lim_df.branch_id,branches):
        if btyp=='line':
            flows[bid]=float(net.res_line.at[bidx,'p_from_mw'])
        else:
            flows[bid]=float(net.res_trafo.at[bidx,'p_hv_mw'])
    return flows

def run_topo(net,outage=None):
    if outage is not None:
        btyp,bidx=outage
        if btyp=='line': net.line.at[bidx,'in_service']=False
        else: net.trafo.at[bidx,'in_service']=False
    try:
        pp.rundcpp(net,trafo_model='t',check_connectivity=False,init='flat')
        return extract_flows(net)
    finally:
        if outage is not None:
            btyp,bidx=outage
            if btyp=='line': net.line.at[bidx,'in_service']=True
            else: net.trafo.at[bidx,'in_service']=True

# Recompute with x=0 and x=1 to inspect active constraints
net0x=build_net(0); net1x=build_net(1)
fbase0=run_topo(net0x); fbase1=run_topo(net1x)
topo={}
topo['base']=(fbase0,fbase1)
for i,(btyp,bidx) in enumerate(branches):
    if removed_conn[i]:
        topo[i]=(run_topo(net0x,outage=(btyp,bidx)), run_topo(net1x,outage=(btyp,bidx)))
    else:
        topo[i]=None

# derive constraints and find binding near optimum high
xmax = 144.898070109983
print('Binding constraints at xmax (within 0.01 MW of limit):')
for label_idx, (f0,f1) in topo.items():
    if f0 is None: continue
    for j,(bidj,(btypj,bidxj)) in enumerate(zip(lim_df.branch_id,branches)):
        if label_idx!='base' and j==label_idx: continue
        a=f0[bidj]; b=f1[bidj]-a
        c = float(lim_df.loc[lim_df.branch_id==bidj,'normal_mw'].iloc[0]) if label_idx=='base' else float(lim_df.loc[lim_df.branch_id==bidj,'emergency_mw'].iloc[0])
        f=a+b*xmax
        margin=abs(f)-c
        if abs(margin)<0.01:
            label = 'base' if label_idx=='base' else f'out_{branches[label_idx]}'
            print(label, '->', bidj, 'flow', f, 'limit', c, 'margin', margin, 'a', a, 'b', b)

# Also verify xmax+ small direct violation on active case
print('\nDirect check at candidate and candidate+0.001 for active topology line_8')
x_list=[xmax, xmax+0.001]
for x in x_list:
    net=build_net(x)
    fout=run_topo(net,outage=('line',8))
    print('x',x,'line_0 flow under out line_8', fout['line_0'], 'emergency line_0', float(lim_df.loc[lim_df.branch_id=='line_0','emergency_mw'].iloc[0]))
