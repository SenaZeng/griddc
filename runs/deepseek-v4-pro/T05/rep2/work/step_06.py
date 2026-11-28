import pandapower as pp, pandas as pd, numpy as np, copy, warnings, networkx as nx, json
warnings.filterwarnings('ignore')

# Load data
net0=pp.from_json('network.json')
gdf=pd.read_csv('generators.csv')
lim=pd.read_csv('limits.csv')
P_L=net0.load.p_mw.sum()
P_tot=gdf.p_max_mw.sum()
print('P_L', P_L, 'Ptot', P_tot, 'capacity_margin', P_tot-P_L)
# Build base net
net=pp.from_json('network.json')
for tbl in ['gen','sgen','ext_grid']:
    if len(net[tbl])>0:
        net[tbl]['in_service']=False
pp.create_ext_grid(net, 0, vm_pu=1.0, name='slack')
# DC load
pp.create_load(net, 2, p_mw=0.0, q_mvar=0.0, name='dc')
# add gen units
for _, row in gdf.iterrows():
    pp.create_gen(net, int(row['bus']), p_mw=0.0, vm_pu=1.0, name=str(row['gen_id']), max_p_mw=float(row['p_max_mw']), min_p_mw=0.0)
# set original load scaling = 1 (h=1)
# net.load.scaling already 1; set p_mw? no.
# map name to pmax
name2pmax=dict(zip(gdf.gen_id, gdf.p_max_mw))

def set_dispatch(net, D):
    alpha=(P_L+D)/P_tot
    for idx,row in net.gen.iterrows():
        name=row['name']
        if name in name2pmax:
            net.gen.at[idx,'p_mw']=name2pmax[name]*alpha
        else:
            net.gen.at[idx,'p_mw']=0.0
    net.load.loc[net.load.name=='dc','p_mw']=D

def run_flows(D, outage=None):
    n=copy.deepcopy(net)
    if outage is not None:
        typ, idx = outage
        n[typ].at[idx,'in_service']=False
    set_dispatch(n, D)
    try:
        pp.rundcpp(n, check_connectivity=True)
        return n.res_line['p_from_mw'].to_numpy(dtype=float), n.res_trafo['p_from_mw'].to_numpy(dtype=float), True
    except Exception as e:
        return None, None, False

# Build branch list and connectivity graph
lines=net0.line[['from_bus','to_bus']].values.tolist()
trafos=net0.trafo[['hv_bus','lv_bus']].values.tolist()
all_edges=[]
branch_edges=[]
for i,(a,b) in enumerate(lines):
    all_edges.append((int(a),int(b),('line',i)))
for i,(a,b) in enumerate(trafos):
    all_edges.append((int(a),int(b),('trafo',i)))

def connected_without(outage):
    G=nx.Graph()
    G.add_nodes_from(range(len(net0.bus)))
    for a,b,key in all_edges:
        if key==outage:
            continue
        G.add_edge(a,b)
    return nx.is_connected(G)

# Test all connected normal
print('normal connected?', connected_without(None))
# compute base flows D=0 and D=1 normal
f0_line, f0_traf, ok = run_flows(0.0)
f1_line, f1_traf, ok1 = run_flows(1.0)
print('runs ok', ok, ok1)
print('line shapes', f0_line.shape, f1_line.shape)
print('trafo shapes', f0_traf.shape, f1_traf.shape)
# Check linearity maybe at D=100
f100_line, f100_traf, ok100 = run_flows(100.0)
print('linearity line max diff', np.max(np.abs(f100_line - (f0_line + 100*(f1_line-f0_line)))))
print('linearity trafo max diff', np.max(np.abs(f100_traf - (f0_traf + 100*(f1_traf-f0_traf)))))
