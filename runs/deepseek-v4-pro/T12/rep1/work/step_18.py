import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json, time, copy, warnings
warnings.filterwarnings('ignore')

t0=time.time()
net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
load0 = net0.load.groupby('bus')['p_mw'].sum()
S = gens.p_max_mw.sum()
limits = pd.read_csv('limits.csv')
branches = limits.branch_id.tolist()
branch_type_index = [(b.split('_')[0], int(b.split('_')[1])) for b in branches]
ext_vm = float(net0.ext_grid.loc[0,'vm_pu']) if len(net0.ext_grid) else 1.0

def build_net(exclude=None):
    net = copy.deepcopy(net0)
    if len(net.ext_grid):
        net.ext_grid.loc[:, 'max_p_mw'] = 1e9
        net.ext_grid.loc[:, 'min_p_mw'] = -1e9
        net.ext_grid.loc[:, 'max_q_mvar'] = 1e9
        net.ext_grid.loc[:, 'min_q_mvar'] = -1e9
    if exclude is not None:
        typ, idx = exclude
        if typ == 'line':
            net.line.loc[idx, 'in_service'] = False
        else:
            net.trafo.loc[idx, 'in_service'] = False
    return net

def set_case(net, h, q):
    total_load = load0.sum()*h + q
    net.load.drop(net.load.index, inplace=True)
    net.sgen.drop(net.sgen.index, inplace=True)
    net.gen.drop(net.gen.index, inplace=True)
    for b, p in load0.items():
        if p == 0: continue
        pp.create_load(net, bus=int(b), p_mw=float(p)*h, controllable=False)
    if q != 0:
        pp.create_load(net, bus=7, p_mw=float(q), controllable=False)
    gen_bus = gens.groupby('bus')['p_max_mw'].sum()
    for b, pmax in gen_bus.items():
        pg = pmax * total_load / S
        if pg != 0:
            vm = ext_vm if b == int(net0.ext_grid.loc[0,'bus']) else 1.0
            pp.create_gen(net, bus=int(b), p_mw=float(pg), vm_pu=vm, controllable=False)
    return net

def run_case(exclude=None, h=1.0, q=0.0):
    net = build_net(exclude)
    set_case(net, h, q)
    pp.rundcpp(net, check_connectivity=False, init='flat')
    return net

def get_flow(net, bid):
    typ, idx = bid.split('_'); idx=int(idx)
    if typ=='line':
        if idx not in net.res_line.index: return None
        return float(net.res_line.loc[idx,'p_from_mw'])
    else:
        if idx not in net.res_trafo.index: return None
        return float(net.res_trafo.loc[idx,'p_hv_mw'])

def is_connected(exclude=None):
    G=nx.Graph(); G.add_nodes_from(range(len(net0.bus)))
    for idx,l in net0.line.iterrows():
        if not l.in_service: continue
        if exclude is not None and exclude==('line',idx): continue
        G.add_edge(int(l.from_bus),int(l.to_bus))
    for idx,t in net0.trafo.iterrows():
        if not t.in_service: continue
        if exclude is not None and exclude==('trafo',idx): continue
        G.add_edge(int(t.hv_bus),int(t.lv_bus))
    return nx.is_connected(G)

cases=[('normal',None)] + [(b, (b.split('_')[0], int(b.split('_')[1]))) for b in branches]
records={}
for case_name, exclude in cases:
    if case_name != 'normal' and not is_connected(exclude):
        records[case_name]=None
        print('skip disconnected', case_name, flush=True)
        continue
    net_beta = run_case(exclude=exclude, h=1.0, q=0.0)
    net_alpha = run_case(exclude=exclude, h=0.0, q=1.0)
    rec={}
    for bid in branches:
        typ, idx = branch_type_index[branches.index(bid)]
        if exclude is not None and (typ,idx)==exclude: continue
        fb=get_flow(net_beta,bid); fa=get_flow(net_alpha,bid)
        if fb is None or fa is None: continue
        rec[bid]={'alpha':fa,'beta':fb}
    records[case_name]=rec
    print('case',case_name,'branches',len(rec),'time',time.time()-t0, flush=True)

with open('flow_coeffs.json','w') as f: json.dump(records,f)
print('saved connected', sum(1 for v in records.values() if v is not None), 'total time', time.time()-t0)
