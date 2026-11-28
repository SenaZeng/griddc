import pandapower as pp
import pandas as pd, numpy as np, json, copy, time

net0=pp.from_json('network.json')
gen_df=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
load_profile=pd.read_csv('load_profile.csv')
ans=json.load(open('answer.json'))
d=np.array(ans['d']); r=np.array(ans['r']); P=158.4
h=load_profile['h'].values; q=P-d+r; T=len(h)
orig_load=net0.load.p_mw.values.copy()
total_pmax=gen_df.p_max_mw.sum()
# precompute unit target indices
targets=[] # (table, idx, pmax)
for _,row in gen_df.iterrows():
    parts=row.gen_id.split('_')
    if parts[0]=='ext':
        typ='ext_grid'; j=int(parts[2])
    else:
        typ=parts[0]; j=int(parts[1])
    targets.append((typ,j,row.p_max_mw))

def configure(net,hour,qval):
    net.load['p_mw'] = hour * orig_load
    mask=net.load.bus==6
    net.load.loc[mask,'p_mw'] += qval
    total_load = hour * orig_load.sum() + qval
    for typ,j,pmax in targets:
        p = pmax/total_pmax*total_load
        if typ=='gen': net.gen.at[j,'p_mw']=p
        elif typ=='sgen': net.sgen.at[j,'p_mw']=p
        else: net.ext_grid.at[j,'p_mw']=p

# Build branch list from limits
branch_infos=[]
for _,row in limits.iterrows():
    bid=row.branch_id
    if bid.startswith('line_'):
        typ='line'; idx=int(bid.split('_')[1])
    else:
        typ='trafo'; idx=int(bid.split('_')[1])
    branch_infos.append((typ,idx,bid,row.normal_mw,row.emergency_mw))

def get_flow_arrays(net):
    return net.res_line['p_from_mw'].values.astype(float), net.res_trafo['p_hv_mw'].values.astype(float)

def check_flows(lf,tf, hour_idx, topology, skip_branch_idx=None):
    # returns min margin and violations
    violations=[]
    min_margin=1e9
    # lines
    for j, (typ,idx,bid,norm,emerg) in enumerate(branch_infos):
        if skip_branch_idx is not None and j==skip_branch_idx: continue
        if typ=='line':
            flow=lf[j]
        else:
            flow=tf[idx]
        limit = norm if topology=='normal' else emerg
        margin = limit - abs(flow)
        if margin < min_margin: min_margin=margin
        if margin < -1e-6:
            violations.append((topology,skip_branch_idx,hour_idx+1,bid,float(flow),float(limit),float(margin)))
    return min_margin, violations

all_viol=[]; overall_min=1e9
t0=time.time()
# Normal topology all hours
net_norm=copy.deepcopy(net0)
for t in range(T):
    configure(net_norm,h[t],q[t])
    pp.rundcpp(net_norm, trafo_model='t')
    lf,tf=get_flow_arrays(net_norm)
    m,v=check_flows(lf,tf,t,'normal')
    if v: all_viol+=v
    if m<overall_min: overall_min=m
print('normal checked, min margin', overall_min, 'time', time.time()-t0)
# N-1 topologies valid except line_9
for k,(typ,idx,bid,norm,emerg) in enumerate(branch_infos):
    if bid=='line_9':
        continue # disconnecting
    net_n1=copy.deepcopy(net0)
    if typ=='line': net_n1.line.at[idx,'in_service']=False
    else: net_n1.trafo.at[idx,'in_service']=False
    for t in range(T):
        configure(net_n1,h[t],q[t])
        pp.rundcpp(net_n1, trafo_model='t')
        lf,tf=get_flow_arrays(net_n1)
        m,v=check_flows(lf,tf,t,'n1',skip_branch_idx=k)
        if v: all_viol+=v
        if m<overall_min: overall_min=m
    if (k+1)%10==0:
        print('checked outage',bid,'min so far',overall_min,'time',time.time()-t0)
print('DONE full validation')
print('overall min margin', overall_min)
print('num violations', len(all_viol))
for v in all_viol[:20]: print(v)
print('elapsed', time.time()-t0)