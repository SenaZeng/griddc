import pandapower as pp
import pandas as pd, numpy as np, networkx as nx, json, warnings
warnings.filterwarnings('ignore')

Psum=3405.0
base_net=pp.from_json('network.json')
bg_total=base_net.load.p_mw.sum()
gen_df=pd.read_csv('generators.csv')
limits_df=pd.read_csv('limits.csv')
load_df=pd.read_csv('load_profile.csv')
P=157.3

def build_net(h,x, out_branch=None):
    net=pp.from_json('network.json')
    net.load['p_mw'] = net.load['p_mw'] * h
    net.load['q_mvar'] = net.load['q_mvar'] * h
    if x != 0:
        pp.create_load(net, bus=7, p_mw=x, q_mvar=0.0)
    total_load = bg_total*h + x
    for _,row in gen_df.iterrows():
        p=row.p_max_mw*total_load/Psum
        if row.gen_id.startswith('gen_'):
            idx=int(row.gen_id.split('_')[1])
            net.gen.at[idx,'p_mw']=p
        elif row.gen_id.startswith('sgen_'):
            idx=int(row.gen_id.split('_')[1])
            net.sgen.at[idx,'p_mw']=p
        elif row.gen_id.startswith('ext_grid_'):
            pass
    if out_branch is not None:
        typ,idx=out_branch
        if typ=='line':
            net.line.at[idx,'in_service']=False
        else:
            net.trafo.at[idx,'in_service']=False
    return net

def extract_flows(net):
    line_flows = net.res_line['p_from_mw'].values.astype(float)
    trafo_flows = net.res_trafo['p_hv_mw'].values.astype(float)
    return np.concatenate([line_flows, trafo_flows])

def calc_scenario(h,x,out_branch=None):
    net=build_net(h,x,out_branch)
    try:
        pp.rundcpp(net, check_connectivity=False, init='flat')
        flows=extract_flows(net)
        return flows, None
    except Exception as e:
        return None, str(e)

def graph_connected(out_branch=None):
    net=pp.from_json('network.json')
    G=nx.Graph()
    G.add_nodes_from(net.bus.index)
    for idx,row in net.line.iterrows():
        if row.in_service and not (out_branch is not None and out_branch==('line',idx)):
            G.add_edge(row.from_bus, row.to_bus)
    for idx,row in net.trafo.iterrows():
        if row.in_service and not (out_branch is not None and out_branch==('trafo',idx)):
            G.add_edge(row.hv_bus, row.lv_bus)
    return nx.is_connected(G)

# base
F_h1,err=calc_scenario(1.0,0.0)
F_x1,err2=calc_scenario(0.0,1.0)
print('base errors',err,err2)
print('F_h1 first',F_h1[:5], 'F_x1 first',F_x1[:5])

# Check linearity random scenario
h=0.7; x=120.0
F_test,err=calc_scenario(h,x)
print('linear check max diff', np.max(np.abs(F_test - (h*F_h1 + x*F_x1))))

# Store branch map
branch_ids=list(limits_df.branch_id)
branch_types=[]
branch_indices=[]
for b in branch_ids:
    typ,idx=b.split('_')
    branch_types.append(typ); branch_indices.append(int(idx))
# limits arrays normal/emerg
Lnorm=limits_df.normal_mw.values.astype(float)
Lemer=limits_df.emergency_mw.values.astype(float)

# Compute intervals per hour for base + N-1
A_base=F_h1; B_base=F_x1

# build contingency list of all branches
cont_list=[]
for typ,idx in zip(branch_types,branch_indices):
    if graph_connected((typ,idx)):
        Fh,Fx,err=None,None,None
        Fh,err=calc_scenario(1.0,0.0,(typ,idx))
        if Fh is not None:
            Fx,err2=calc_scenario(0.0,1.0,(typ,idx))
        if Fh is not None and Fx is not None:
            cont_list.append((typ,idx,Fh,Fx))
        else:
            print('calc fail',typ,idx,err,err2)
    else:
        print('disconnected skip',typ,idx)
print('contingencies computed',len(cont_list), 'of',len(branch_ids))

# Save coefficients
np.savez('coeffs.npz', F_h1=F_h1, F_x1=F_x1,
         cont_types=np.array([c[0] for c in cont_list]),
         cont_indices=np.array([c[1] for c in cont_list]),
         cont_Fh=np.array([c[2] for c in cont_list]),
         cont_Fx=np.array([c[3] for c in cont_list]),
         branch_ids=np.array(branch_ids), branch_types=np.array(branch_types),
         branch_indices=np.array(branch_indices), Lnorm=Lnorm, Lemer=Lemer)
print('saved coeffs')

# Function interval for a given h from coefficients
def interval_for_h(h):
    lb=-np.inf; ub=np.inf
    # base all branches
    for i in range(len(branch_ids)):
        a=A_base[i]; b=B_base[i]
        # a*h + b*x <= L and >= -L
        if abs(b)<1e-12:
            if abs(a*h)>Lnorm[i]+1e-9:
                return None
        else:
            lo=(-Lnorm[i]-a*h)/b
            hi=(Lnorm[i]-a*h)/b
            if b<0: lo,hi=hi,lo
            lb=max(lb,lo); ub=min(ub,hi)
    # contingencies
    for ci in range(len(cont_list)):
        typ=cont_list[ci][0]; idx=cont_list[ci][1]
        Fh=cont_list[ci][2]; Fx=cont_list[ci][3]
        # branch j in limits, skip the outage branch itself? if same typ idx skip
        for j in range(len(branch_ids)):
            if branch_types[j]==typ and branch_indices[j]==idx:
                continue
            a=Fh[j]; b=Fx[j]
            if abs(b)<1e-12:
                if abs(a*h)>Lemer[j]+1e-9:
                    return None
            else:
                lo=(-Lemer[j]-a*h)/b
                hi=(Lemer[j]-a*h)/b
                if b<0: lo,hi=hi,lo
                lb=max(lb,lo); ub=min(ub,hi)
    # x >=0
    lb=max(lb,0.0)
    if lb>ub+1e-9:
        return None
    return (lb,ub)

hours=load_df.h.values
intervals=[]
for h in hours:
    intervals.append(interval_for_h(h))
print('num infeasible intervals', sum(iv is None for iv in intervals))
print('first 10 intervals')
for t,h in enumerate(hours[:10]):
    print(t+1,h,intervals[t])
# Check P feasible?
print('P inside?')
for t,iv in enumerate(intervals):
    if iv is None or not (iv[0]<=P<=iv[1]):
        print('hour',t+1,'h',hours[t],'iv',iv,'P',P)
        if t>5: break
# Save intervals
with open('intervals.json','w') as f:
    json.dump({'hours':hours.tolist(), 'intervals':[None if iv is None else list(iv) for iv in intervals]}, f, indent=2)
print('saved intervals')