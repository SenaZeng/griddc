import pandapower as pp, pandas as pd, numpy as np, copy, warnings, networkx as nx, json
warnings.filterwarnings('ignore')

# Data
net0=pp.from_json('network.json')
gdf=pd.read_csv('generators.csv')
limdf=pd.read_csv('limits.csv')
P_L=float(net0.load.p_mw.sum())
P_tot=float(gdf.p_max_mw.sum())
print('P_L',P_L,'P_tot',P_tot,'margin',P_tot-P_L)

# Base net
net=pp.from_json('network.json')
for tbl in ['gen','sgen','ext_grid']:
    if len(net[tbl])>0:
        net[tbl]['in_service']=False
pp.create_ext_grid(net,0,vm_pu=1.0,name='slack')
pp.create_load(net,2,p_mw=0.0,q_mvar=0.0,name='dc')
for _,row in gdf.iterrows():
    pp.create_gen(net,int(row['bus']),p_mw=0.0,vm_pu=1.0,name=str(row['gen_id']),max_p_mw=float(row['p_max_mw']),min_p_mw=0.0)
name2pmax=dict(zip(gdf.gen_id,gdf.p_max_mw))

def set_dispatch(n,D):
    alpha=(P_L+D)/P_tot
    for idx,row in n.gen.iterrows():
        nm=row['name']
        if nm in name2pmax:
            n.gen.at[idx,'p_mw']=name2pmax[nm]*alpha
        else:
            n.gen.at[idx,'p_mw']=0.0
    n.load.loc[n.load.name=='dc','p_mw']=D

def compute_flows(D,outage=None):
    n=copy.deepcopy(net)
    if outage is not None:
        typ,idx=outage
        n[typ].at[idx,'in_service']=False
    set_dispatch(n,D)
    pp.rundcpp(n, check_connectivity=True)
    return (n.res_line['p_from_mw'].to_numpy(dtype=float),
            n.res_trafo['p_from_mw'].to_numpy(dtype=float))

# branch graph edges
line_edges=[(int(a),int(b)) for a,b in net0.line[['from_bus','to_bus']].values]
trafo_edges=[(int(a),int(b)) for a,b in net0.trafo[['hv_bus','lv_bus']].values]
all_branch_keys=[('line',i) for i in range(len(net0.line))]+[('trafo',i) for i in range(len(net0.trafo))]
all_edges=[(int(a),int(b),key) for a,b,key in zip([e[0] for e in line_edges]+[e[0] for e in trafo_edges],
                                                   [e[1] for e in line_edges]+[e[1] for e in trafo_edges],
                                                   all_branch_keys)]

def is_connected(outage=None):
    G=nx.Graph()
    G.add_nodes_from(range(len(net0.bus)))
    for a,b,key in all_edges:
        if key!=outage:
            G.add_edge(a,b)
    return nx.is_connected(G)

# collect topologies
topos=[('normal',None)] if is_connected(None) else []
for key in all_branch_keys:
    if is_connected(key):
        topos.append(('outage_'+key[0]+'_'+str(key[1]), key))
print('number topologies', len(topos), 'of', 1+len(all_branch_keys))

# compute coefficients and bounds
flow_data={}
for label,outage in topos:
    f0l,f0t=compute_flows(0.0,outage)
    f1l,f1t=compute_flows(1.0,outage)
    flow_data[label]={'outage':outage,'f0_line':f0l,'c_line':f1l-f0l,'f0_traf':f0t,'c_traf':f1t-f0t}
    # check linearity at D=10 maybe for one? skip
print('computed flows for all connected topologies')

# constraints processing
# build limit lookup: for line_i normal/emergency, trafo_i normal/emergency
normal_lim={}
emerg_lim={}
for _,r in limdf.iterrows():
    bid=r['branch_id']
    normal_lim[bid]=float(r['normal_mw'])
    emerg_lim[bid]=float(r['emergency_mw'])

def branch_id(typ,idx):
    return f'{typ}_{idx}'

upper_bounds=[]  # (Dmax, description)
lower_bounds=[]  # (Dmin, description) to ensure feasible
# capacity upper bound
upper_bounds.append((P_tot-P_L,'generation_capacity'))
# D>=0 lower bound
lower_bounds.append((0.0,'D_nonneg'))

for label,data in flow_data.items():
    outage=data['outage']
    for typ in ['line','traf']:
        if typ=='line':
            f0arr=data['f0_line']; carr=data['c_line']; n=len(net0.line)
        else:
            f0arr=data['f0_traf']; carr=data['c_traf']; n=len(net0.trafo)
        for idx in range(n):
            bid=branch_id(typ,idx)
            if outage is not None and outage==(typ,idx):
                continue # outaged branch not monitored
            limit=normal_lim[bid] if outage is None else emerg_lim[bid]
            f0=float(f0arr[idx]); c=float(carr[idx])
            # upper f <= L
            rhs=limit-f0
            if c>1e-12:
                upper_bounds.append((rhs/c, f'{label}:{bid}:upper'))
            elif c<-1e-12:
                lower_bounds.append((rhs/c, f'{label}:{bid}:upper_lower')) # D >= rhs/c (rhs/c may be neg)
            else:
                if rhs < -1e-8:
                    print('constant violation upper',label,bid,f0,limit)
            # lower -L <= f
            rhs2=limit+f0
            a=-c
            if a>1e-12:
                upper_bounds.append((rhs2/a, f'{label}:{bid}:lower'))
            elif a<-1e-12:
                lower_bounds.append((rhs2/a, f'{label}:{bid}:lower_lower'))
            else:
                if rhs2 < -1e-8:
                    print('constant violation lower',label,bid,f0,limit)

# determine max D
max_lower=max([v for v,_ in lower_bounds])
min_upper=min([v for v,_ in upper_bounds])
print('max_lower',max_lower)
print('min_upper',min_upper)
# find limiting upper bounds
candidates=[(v,desc) for v,desc in upper_bounds if abs(v-min_upper)<1e-7]
print('limiting upper bounds:')
for v,desc in candidates:
    print(v,desc)
print('lower bounds near max:')
for v,desc in lower_bounds:
    if abs(v-max_lower)<1e-7:
        print(v,desc)
Dmax=min_upper
print('Dmax',Dmax)
print('capacity margin',P_tot-P_L)
