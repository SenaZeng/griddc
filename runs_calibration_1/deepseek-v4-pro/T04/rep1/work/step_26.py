import pandapower as pp, numpy as np, pandas as pd, json, copy, time
from scipy.optimize import linprog
from pandapower.pypower.makePTDF import makePTDF
from pandapower.pypower.idx_brch import BR_STATUS

# Load data
net=pp.from_json('network.json')
gens=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
load_profile=pd.read_csv('load_profile.csv')
h=float(load_profile['h'].iloc[0])  # 1.0

# Background load per bus (positive MW)
load_bus=np.zeros(24)
for _,r in net.load.iterrows():
    if r.in_service:
        load_bus[int(r.bus)] += r.p_mw * h
total_load=load_bus.sum()
print('total_load', total_load)

# Generator incidence and bounds
ngen=len(gens)
gen_bus=gens['bus'].values.astype(int)
pmax=gens['p_max_mw'].values.astype(float)
G=np.zeros((24, ngen))
for i,b in enumerate(gen_bus):
    G[b,i]=1.0
print('ngen', ngen, 'sum pmax', pmax.sum())

# Branch limits in branch order (line 0..32, trafo 0..4)
# limits.csv rows should be 33 lines then 5 trafos
normal=np.array(limits['normal_mw'].values, dtype=float)
emergency=np.array(limits['emergency_mw'].values, dtype=float)
n_branch=len(net.line)+len(net.trafo)
print('n_branch', n_branch, 'limits rows', len(normal))
assert len(normal)==n_branch

# Get ppc by running dc once
pp.rundcpp(net, check_connectivity=False)
ppc=net['_ppc']
baseMVA=ppc['baseMVA']
bus=ppc['bus'].copy()
branch=ppc['branch'].copy()
slack=int(net.ext_grid.bus.iloc[0])
print('slack bus', slack)

# PTDF base
t=time.time()
H_base=makePTDF(baseMVA, bus, branch, slack=slack)
print('base ptdf computed', H_base.shape, 'time', time.time()-t)

# identify bridge line_9? We'll skip any outage where graph disconnected by networkx
import networkx as nx
Ggraph=nx.Graph()
for _,r in net.line.iterrows():
    if r.in_service:
        Ggraph.add_edge(int(r.from_bus), int(r.to_bus))
for _,r in net.trafo.iterrows():
    if r.in_service:
        Ggraph.add_edge(int(r.hv_bus), int(r.lv_bus))

# compute PTDF for each outage
H_list=[H_base]
scenario_info=[{'outage': None, 'limit': normal}]
for k in range(n_branch):
    # branch k corresponds line if k<33 else trafo idx k-33
    if k < len(net.line):
        f=int(net.line.loc[k,'from_bus']); t=int(net.line.loc[k,'to_bus'])
    else:
        f=int(net.trafo.loc[k-len(net.line),'hv_bus']); t=int(net.trafo.loc[k-len(net.line),'lv_bus'])
    # check connectivity after removing edge (line_9 bridge)
    H=Ggraph.copy(); 
    if H.has_edge(f,t): H.remove_edge(f,t)
    if not nx.is_connected(H):
        print('skip disconnected outage', k, f,t)
        continue
    branch_out=branch.copy()
    branch_out[k, BR_STATUS]=0.0
    H_out=makePTDF(baseMVA, bus, branch_out, slack=slack)
    H_list.append(H_out)
    lim=emergency.copy()
    scenario_info.append({'outage': k, 'limit': lim})
print('scenarios', len(H_list))

# Build LP
nvar=ngen+1
# objective minimize -dc
c=np.zeros(nvar); c[-1]=-1.0
# bounds
bounds=[(0.0, pmax[i]) for i in range(ngen)] + [(0.0, None)]
# equality sum(p) - dc = total_load
A_eq=np.zeros((1,nvar)); A_eq[0,:ngen]=1.0; A_eq[0,-1]=-1.0
b_eq=np.array([total_load])

A_rows=[]; b_rows=[]
dc_vec=np.zeros(24); dc_vec[1]=1.0  # data center at bus 1
for s_idx,(H, info) in enumerate(zip(H_list, scenario_info)):
    k=info['outage']
    lim=info['limit']
    # coefficient of flow on p: H @ G
    flow_p = H @ G  # 38 x ngen
    flow_dc = H @ dc_vec  # 38
    # flow = flow_p @ p - H@load_bus - flow_dc*dc
    # For each branch j: flow <= lim -> flow_p p - flow_dc dc <= lim + H@load
    # -flow <= lim -> -flow_p p + flow_dc dc <= lim - H@load
    Hload = H @ load_bus
    for j in range(n_branch):
        if s_idx==0:
            # base normal all branches
            pass
        else:
            if j==k:
                continue
        # positive flow constraint
        row=np.zeros(nvar)
        row[:ngen]=flow_p[j,:]
        row[-1]=-flow_dc[j]
        A_rows.append(row)
        b_rows.append(lim[j] + Hload[j])
        # negative flow constraint
        row=np.zeros(nvar)
        row[:ngen]=-flow_p[j,:]
        row[-1]=flow_dc[j]
        A_rows.append(row)
        b_rows.append(lim[j] - Hload[j])
A_ub=np.array(A_rows)
b_ub=np.array(b_rows)
print('A_ub shape', A_ub.shape)
# solve
res=linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method='highs')
print('success', res.success, res.message)
print('objective dc', -res.fun)
print('status', res.status)
x=res.x
p=x[:ngen]
dc=x[-1]
print('dc max', dc)
print('sum gen', p.sum(), 'expected', total_load+dc)
print('dispatch')
for name,val in zip(gens['gen_id'], p):
    print(name, val)
# Save solution for inspection
np.save('ptdf_list.npy', np.array(H_list), allow_pickle=True)
np.save('lp_solution.npy', x)
with open('lp_dispatch.json','w') as f:
    json.dump({'value': float(dc), 'dispatch': {name: float(val) for name,val in zip(gens['gen_id'],p)}}, f, indent=2)
print('saved')