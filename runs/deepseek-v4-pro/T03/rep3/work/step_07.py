import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json, time

net0=pp.from_json('network.json')
gen_df=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
Pmax_total=gen_df.p_max_mw.sum()
bg_load=net0.load.p_mw.sum()
print('Pmax_total',Pmax_total,'bg_load',bg_load)

# Precompute bus gen max from generators.csv
bus_gen_max = gen_df.groupby('bus')['p_max_mw'].sum().to_dict()

def build_net(Pdc):
    net=pp.from_json('network.json')
    net.gen.in_service=False
    net.sgen.in_service=False
    net.load.in_service=True
    if Pdc!=0:
        pp.create_load(net, 1, p_mw=float(Pdc), q_mvar=0, name='dc')
    total_load=bg_load+float(Pdc)
    alpha=total_load/Pmax_total
    for bus, pmax in bus_gen_max.items():
        pm=pmax*alpha
        pp.create_sgen(net, int(bus), p_mw=float(pm), q_mvar=0, name=f'unit_bus{bus}')
    return net

def get_flows(net):
    # ensure result exists
    return np.concatenate([net.res_line.p_from_mw.values.astype(float),
                           net.res_trafo.p_hv_mw.values.astype(float)])

def connected_without(net, k):
    G=nx.Graph()
    G.add_nodes_from(net.bus.index.tolist())
    for idx,row in net.line.iterrows():
        if int(row.in_service) and idx!= (k if k<len(net.line) else -1):
            G.add_edge(int(row.from_bus), int(row.to_bus))
    for idx,row in net.trafo.iterrows():
        if int(row.in_service) and (idx+len(net.line)) != k:
            G.add_edge(int(row.hv_bus), int(row.lv_bus))
    return nx.is_connected(G)

def run_case(k=None):
    """k=None base, else outage branch index in limits order."""
    # evaluate at Pdc=0 and 1
    flows=[]
    for Pdc in [0.0,1.0]:
        net=build_net(Pdc)
        if k is not None:
            if k < len(net.line):
                net.line.at[k,'in_service']=False
            else:
                net.trafo.at[k-len(net.line),'in_service']=False
        pp.rundcpp(net, check_connectivity=False)
        flows.append(get_flows(net))
    return np.array(flows) # shape 2 x n_branch

n_branch=len(limits)
all_F0=[]
all_S=[]
# base
start=time.time()
F=run_case(None)
base_F0=F[0]; base_S=F[1]-F[0]
print('base flows at 0 first 5', base_F0[:5])
print('base sens first 5', base_S[:5])
# constraints intervals
lo=0.0; hi=np.inf
cons=[]
def add_abs_constraint(name, F0, S, limit):
    global lo,hi
    # |F0 + S x| <= limit -> -limit <= F0+S x <= limit
    if abs(S)<1e-12:
        if abs(F0)>limit+1e-9:
            return False
        return True
    # lower bound: ( -limit - F0)/S if S>0 ; (limit - F0)/S if S<0 ? Let's derive:
    # S>0: x >= (-limit-F0)/S and x <= (limit-F0)/S
    # S<0: x >= (limit-F0)/S and x <= (-limit-F0)/S
    if S>0:
        a=(-limit-F0)/S
        b=(limit-F0)/S
    else:
        a=(limit-F0)/S
        b=(-limit-F0)/S
    if a>b:
        return False
    lo=max(lo,a); hi=min(hi,b)
    return True

ok=True
for j,row in limits.iterrows():
    ok=add_abs_constraint(f'base {row.branch_id}', base_F0[j], base_S[j], row.normal_mw)
    if not ok:
        print('base infeasible at',row.branch_id, base_F0[j], base_S[j], row.normal_mw)
        break
print('after base constraints lo,hi',lo,hi)

# N-1 cases
if ok:
    for k,row in limits.iterrows():
        # connectivity skip
        net_tmp=build_net(0)
        # need net line/trafo original in_service, build_net already from json in service; check
        if not connected_without(net_tmp,k):
            print('skip disconnected outage',row.branch_id)
            continue
        F=run_case(k)
        F0=F[0]; S=F[1]-F[0]
        for j,limrow in limits.iterrows():
            if j==k:
                # outage branch flow zero; maybe skip
                continue
            ok=add_abs_constraint(f'{row.branch_id} -> {limrow.branch_id}', F0[j], S[j], limrow.emergency_mw)
            if not ok:
                print('N-1 infeasible at outage',row.branch_id,'branch',limrow.branch_id,'F0',F0[j],'S',S[j],'lim',limrow.emergency_mw,'lo,hi',lo,hi)
                break
        if not ok:
            break
        if hi<lo:
            print('interval empty at outage',row.branch_id)
            break
        print('after outage',row.branch_id,'lo,hi',lo,hi)

print('FINAL lo,hi',lo,hi,'time',time.time()-start)
if hi>=lo and hi<1e20:
    maxP=hi
else:
    maxP=None
print('max',maxP)
