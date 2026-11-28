import pandapower as pp, pandas as pd, numpy as np, copy, warnings, networkx as nx, json
warnings.filterwarnings('ignore')

net0=pp.from_json('network.json')
gdf=pd.read_csv('generators.csv')
limdf=pd.read_csv('limits.csv')
P_L=float(net0.load.p_mw.sum()); P_tot=float(gdf.p_max_mw.sum())
Dmax=106.80738385818869

net=pp.from_json('network.json')
for tbl in ['gen','sgen','ext_grid']:
    if len(net[tbl])>0: net[tbl]['in_service']=False
pp.create_ext_grid(net,0,vm_pu=1.0,name='slack')
pp.create_load(net,2,p_mw=0.0,q_mvar=0.0,name='dc')
for _,row in gdf.iterrows():
    pp.create_gen(net,int(row['bus']),p_mw=0.0,vm_pu=1.0,name=str(row['gen_id']),max_p_mw=float(row['p_max_mw']),min_p_mw=0.0)
name2pmax=dict(zip(gdf.gen_id,gdf.p_max_mw))

def set_dispatch(n,D):
    alpha=(P_L+D)/P_tot
    for idx,row in n.gen.iterrows():
        nm=row['name']
        if nm in name2pmax: n.gen.at[idx,'p_mw']=name2pmax[nm]*alpha
        else: n.gen.at[idx,'p_mw']=0.0
    n.load.loc[n.load.name=='dc','p_mw']=D

def compute_flows(D,outage=None):
    n=copy.deepcopy(net)
    if outage is not None:
        typ,idx=outage; n[typ].at[idx,'in_service']=False
    set_dispatch(n,D)
    pp.rundcpp(n, check_connectivity=True)
    return n.res_line['p_from_mw'].to_numpy(dtype=float), n.res_trafo['p_hv_mw'].to_numpy(dtype=float)

line_edges=[(int(a),int(b)) for a,b in net0.line[['from_bus','to_bus']].values]
trafo_edges=[(int(a),int(b)) for a,b in net0.trafo[['hv_bus','lv_bus']].values]
all_branch_keys=[('line',i) for i in range(len(net0.line))]+[('trafo',i) for i in range(len(net0.trafo))]
all_edges=[(int(e[0]),int(e[1]),key) for e,key in zip(line_edges+trafo_edges, all_branch_keys)]
def is_connected(outage=None):
    G=nx.Graph(); G.add_nodes_from(range(len(net0.bus)))
    for a,b,key in all_edges:
        if key!=outage: G.add_edge(a,b)
    return nx.is_connected(G)
topos=[('normal',None)]
for key in all_branch_keys:
    if is_connected(key): topos.append((key[0]+'_'+str(key[1]), key))

normal_lim={}; emerg_lim={}
for _,r in limdf.iterrows():
    normal_lim[r['branch_id']]=float(r['normal_mw']); emerg_lim[r['branch_id']]=float(r['emergency_mw'])
def bid(typ,idx): return f'{typ}_{idx}'

near=[]
for label,outage in topos:
    fl,ft=compute_flows(Dmax,outage)
    for typ,arr,n in [('line',fl,len(net0.line)),('trafo',ft,len(net0.trafo))]:
        for idx in range(n):
            b=bid(typ,idx)
            if outage is not None and outage==(typ,idx): continue
            limit=normal_lim[b] if outage is None else emerg_lim[b]
            flow=float(arr[idx])
            util=abs(flow)/limit
            if util >= 0.999 - 1e-9:
                near.append((util,b,outage[0]+'_'+str(outage[1]) if outage else None,flow,limit))
near_sorted=sorted(near, key=lambda x:-x[0])
print('num near',len(near_sorted))
for x in near_sorted:
    print(x)
print('gen ratio', (P_L+Dmax)/P_tot, '>=0.999?', (P_L+Dmax)/P_tot>=0.999)
