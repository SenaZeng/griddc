import pandapower as pp, pandas as pd, numpy as np, networkx as nx, copy, warnings, json
warnings.filterwarnings('ignore')
net=pp.from_json('network.json')
gen_df=pd.read_csv('generators.csv')
limits_df=pd.read_csv('limits.csv')
P_bg=float(net.load.p_mw.sum()); G_total=float(gen_df.p_max_mw.sum()); bus_dc=13
limits_df.loc[limits_df.branch_id=='line_17','normal_mw']=460.121
limits_df.loc[limits_df.branch_id=='line_17','emergency_mw']=552.145
branches=[]
for _,row in limits_df.iterrows():
    bid=row.branch_id
    if bid.startswith('line_'):
        el='line'; idx=int(bid.split('_')[1])
    else:
        el='trafo'; idx=int(bid.split('_')[1])
    branches.append((bid,el,idx,int(row.from_bus),int(row.to_bus),float(row.normal_mw),float(row.emergency_mw)))

net.ext_grid.at[0,'in_service']=False
pp.create_ext_grid(net, bus=16, vm_pu=1.0, p_mw=0.0, min_p_mw=-1e9, max_p_mw=1e9, name='dummy_slack')
pp.create_gen(net, bus=12, p_mw=0.0, max_p_mw=197.0, min_p_mw=0.0, name='ext_grid_as_gen')
orig_load=net.load.p_mw.copy()

def set_scenario(n,x):
    ratio=(P_bg+x)/G_total
    for _,row in gen_df.iterrows():
        gid=row.gen_id
        if gid.startswith('gen_'):
            n.gen.at[int(gid.split('_')[1]),'p_mw']=float(row.p_max_mw)*ratio
        elif gid.startswith('sgen_'):
            n.sgen.at[int(gid.split('_')[1]),'p_mw']=float(row.p_max_mw)*ratio
        elif gid.startswith('ext_grid_'):
            n.gen.loc[n.gen.name=='ext_grid_as_gen','p_mw']=float(row.p_max_mw)*ratio
    n.load['p_mw']=orig_load.copy()
    n.load.loc[n.load.bus==bus_dc,'p_mw'] += x
    return n

def run_case(x,out=None):
    n=copy.deepcopy(net); set_scenario(n,x)
    if out is not None:
        el,idx=out
        if el=='line': n.line.at[idx,'in_service']=False
        else: n.trafo.at[idx,'in_service']=False
    pp.rundcpp(n, check_connectivity=False, init='dc')
    return n

def get_flow(n,el,idx):
    return float(n.res_line.at[idx,'p_from_mw']) if el=='line' else float(n.res_trafo.at[idx,'p_hv_mw'])

# compute sensitivity with delta=10 and delta=100 for limiting line normal line_9
for delta in [1,10,100,200]:
    n0=run_case(0); nd=run_case(delta)
    f0=get_flow(n0,'line',9); fd=get_flow(nd,'line',9)
    s=(fd-f0)/delta
    ub=(146.99-f0)/s
    print('delta',delta,'f0',f0,'s',s,'ub',ub)

x=257.41025000000207
# verify normal
n=run_case(x)
max_vio=0; worst=[]
for bid,el,idx,fb,tb,norm,emer in branches:
    f=get_flow(n,el,idx); margin=norm-abs(f)
    if margin < -1e-6:
        worst.append(('normal',bid,f,norm,margin))
print('normal worst violations', worst[:5], 'count', len(worst))
print('normal line_9 flow at x', get_flow(n,'line',9))
# verify n-1 for connected
def connected_after(out):
    G=nx.Graph(); G.add_nodes_from(range(len(net.bus)))
    for bid,el,idx,fb,tb,norm,emer in branches:
        if (el,idx)!=out: G.add_edge(fb,tb)
    return nx.is_connected(G)
max_vio_n1=0; worst_n1=[]
for bid,el,idx,fb,tb,norm,emer in branches:
    out=(el,idx)
    if not connected_after(out): continue
    c=run_case(x,out)
    for b2,el2,idx2,fb2,tb2,norm2,emer2 in branches:
        if (el2,idx2)==out: continue
        f=get_flow(c,el2,idx2); margin=emer2-abs(f)
        if margin < -1e-6:
            worst_n1.append((bid,b2,f,emer2,margin))
print('n-1 worst violations', worst_n1[:10], 'count', len(worst_n1))
print('gen max slack capacity check: x <= G_total-P_bg =', G_total-P_bg)
# print some margins near zero
margins=[]
for bid,el,idx,fb,tb,norm,emer in branches:
    f=get_flow(n,el,idx); margins.append((norm-abs(f), 'N', bid, f, norm))
for bid,el,idx,fb,tb,norm,emer in branches:
    out=(el,idx)
    if not connected_after(out): continue
    c=run_case(x,out)
    for b2,el2,idx2,fb2,tb2,norm2,emer2 in branches:
        if (el2,idx2)==out: continue
        f=get_flow(c,el2,idx2); margins.append((emer2-abs(f), 'N-1 '+bid, b2, f, emer2))
margins_sorted=sorted(margins, key=lambda t:t[0])[:20]
for m in margins_sorted:
    print(m)
