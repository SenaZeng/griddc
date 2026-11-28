import pandapower as pp, pandas as pd, numpy as np, copy, networkx as nx, time
from scipy.optimize import linprog

net0=pp.from_json('network.json')
line_indices=list(net0.line.index); trafo_indices=list(net0.trafo.index)
branch_ids=[f'line_{i}' for i in line_indices]+[f'trafo_{i}' for i in trafo_indices]
limits=pd.read_csv('limits.csv')
limit_map={r.branch_id:(r.normal_mw,r.emergency_mw) for _,r in limits.iterrows()}
normal_lim=np.array([limit_map[b][0] for b in branch_ids])
emerg_lim=np.array([limit_map[b][1] for b in branch_ids])

slack=0  # different slack
non_slack=[b for b in net0.bus.index if b!=slack]
print('slack',slack,'non_slack',non_slack)

def branch_flows(net):
    vals=[]
    vals.extend(net.res_line.loc[line_indices,'p_from_mw'].to_numpy(dtype=float))
    vals.extend(net.res_trafo.loc[trafo_indices,'p_hv_mw'].to_numpy(dtype=float))
    return np.array(vals)

def connected(net):
    G=nx.Graph(); G.add_nodes_from(net.bus.index)
    for _,l in net.line.iterrows():
        if l.in_service: G.add_edge(int(l.from_bus),int(l.to_bus))
    for _,t in net.trafo.iterrows():
        if t.in_service: G.add_edge(int(t.hv_bus),int(t.lv_bus))
    return nx.is_connected(G)

def clean_base():
    net=copy.deepcopy(net0)
    net.load['in_service']=False; net.sgen['in_service']=False; net.gen['in_service']=False
    return net

def ptdf(net):
    P=np.zeros((len(branch_ids),len(non_slack)))
    for col,j in enumerate(non_slack):
        gidx=pp.create_gen(net,int(j),p_mw=1.0,max_p_mw=1000,min_p_mw=-1000,vm_pu=1.0,name='ptdf_tmp')
        pp.rundcpp(net,trafo_model='pi',check_connectivity=False,init='flat')
        P[:,col]=branch_flows(net)
        net.gen.drop(gidx,inplace=True)
    return P

t0=time.time()
normal_ptdf=ptdf(clean_base())
cont_ptdfs=[]; cont_ids=[]
for pos,bid in enumerate(branch_ids):
    typ,idx=bid.split('_'); idx=int(idx)
    net=clean_base()
    if typ=='line': net.line.at[idx,'in_service']=False
    else: net.trafo.at[idx,'in_service']=False
    if not connected(net): continue
    cont_ptdfs.append(ptdf(net)); cont_ids.append(bid)
cont_ptdfs=np.array(cont_ptdfs)
print('computed', normal_ptdf.shape, cont_ptdfs.shape, 'time', time.time()-t0)

gen_df=pd.read_csv('generators.csv')
n_gen=len(gen_df); buses=gen_df.bus.to_numpy(); pmax=gen_df.p_max_mw.to_numpy(float)
bg=np.zeros(len(net0.bus))
for b,v in net0.load.groupby('bus')['p_mw'].sum().items(): bg[int(b)]=v
total_load=bg.sum()
bus_to_pos={b:i for i,b in enumerate(non_slack)}
C=np.zeros((len(non_slack),n_gen))
for i,b in enumerate(buses):
    if int(b) in bus_to_pos: C[bus_to_pos[int(b)],i]=1
L=np.array([bg[b] for b in non_slack])
e=np.zeros(len(non_slack)); e[bus_to_pos[1]]=1

def add_ineq(A_list,b_list,Pmat,lims):
    M=Pmat@C; v=Pmat@e; sh=Pmat@L
    A_list.append(np.vstack([np.hstack([M,-v[:,None]]), np.hstack([-M,v[:,None]])]))
    b_list.append(np.concatenate([lims+sh, lims-sh]))

A_list=[]; b_list=[]
add_ineq(A_list,b_list,normal_ptdf,normal_lim)
for Pmat in cont_ptdfs: add_ineq(A_list,b_list,Pmat,emerg_lim)
A_ub=np.vstack(A_list); b_ub=np.concatenate(b_list)
A_eq=np.zeros((1,n_gen+1)); A_eq[0,:n_gen]=1; A_eq[0,n_gen]=-1
b_eq=np.array([total_load])
bounds=[(0,pmax[i]) for i in range(n_gen)]+[(0,None)]
c=np.zeros(n_gen+1); c[n_gen]=-1
res=linprog(c,A_ub=A_ub,b_ub=b_ub,A_eq=A_eq,b_eq=b_eq,bounds=bounds,method='highs')
print('success',res.success,'Pdc', -res.fun)
print('diff from previous', -res.fun - 202.36365095482694)
