import pandapower as pp
import pandas as pd, numpy as np, json, copy, time

net0=pp.from_json('network.json')
gen_df=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
load_profile=pd.read_csv('load_profile.csv')
ans=json.load(open('answer_eps_1e-05.json'))
d=np.array(ans['d']); r=np.array(ans['r']); P=158.4
h=load_profile['h'].values; q=P-d+r; T=len(h)
orig_load=net0.load.p_mw.values.copy()
total_pmax=gen_df.p_max_mw.sum()
targets=[]
for _,row in gen_df.iterrows():
    parts=row.gen_id.split('_')
    if parts[0]=='ext': typ='ext_grid'; j=int(parts[2])
    else: typ=parts[0]; j=int(parts[1])
    targets.append((typ,j,row.p_max_mw))

def configure(net,hour,qval):
    net.load['p_mw']=hour*orig_load
    mask=net.load.bus==6; net.load.loc[mask,'p_mw'] += qval
    total_load=hour*orig_load.sum()+qval
    for typ,j,pmax in targets:
        p=pmax/total_pmax*total_load
        if typ=='gen': net.gen.at[j,'p_mw']=p
        elif typ=='sgen': net.sgen.at[j,'p_mw']=p
        else: net.ext_grid.at[j,'p_mw']=p

branch_infos=[]
for _,row in limits.iterrows():
    bid=row.branch_id
    if bid.startswith('line_'): typ='line'; idx=int(bid.split('_')[1])
    else: typ='trafo'; idx=int(bid.split('_')[1])
    branch_infos.append((typ,idx,bid,row.normal_mw,row.emergency_mw))

def get_flows(net): return net.res_line['p_from_mw'].values.astype(float), net.res_trafo['p_hv_mw'].values.astype(float)

def check(lf,tf,t,topo,skip):
    min_m=1e9; bad=[]
    for j,(typ,idx,bid,norm,emerg) in enumerate(branch_infos):
        if j==skip: continue
        flow=lf[j] if typ=='line' else tf[idx]
        limit=norm if topo=='normal' else emerg
        margin=limit-abs(flow)
        if margin<min_m: min_m=margin
        if margin < -1e-6:
            bad.append((topo,skip,t+1,bid,float(flow),float(limit),float(margin)))
    return min_m,bad

all_bad=[]; overall=1e9; t0=time.time()
# normal
net=copy.deepcopy(net0)
for t in range(T):
    configure(net,h[t],q[t]); pp.rundcpp(net, trafo_model='t')
    lf,tf=get_flows(net); m,b=check(lf,tf,t,'normal',None); overall=min(overall,m); all_bad+=b
print('normal min',overall)
for k,(typ,idx,bid,norm,emerg) in enumerate(branch_infos):
    if bid=='line_9': continue
    net1=copy.deepcopy(net0)
    if typ=='line': net1.line.at[idx,'in_service']=False
    else: net1.trafo.at[idx,'in_service']=False
    for t in range(T):
        configure(net1,h[t],q[t]); pp.rundcpp(net1, trafo_model='t')
        lf,tf=get_flows(net1); m,b=check(lf,tf,t,'n1',k); overall=min(overall,m); all_bad+=b
    if (k+1)%10==0: print('outage',bid,'min',overall,'elapsed',time.time()-t0)
print('DONE overall min margin', overall, 'bad', len(all_bad))
for b in all_bad[:10]: print(b)
print('elapsed',time.time()-t0)