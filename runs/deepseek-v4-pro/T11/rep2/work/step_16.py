import pandapower as pp, pandas as pd, numpy as np, networkx as nx, warnings, time, json
warnings.filterwarnings('ignore')
# Load solution
sol=np.load('final_lp_eps.npz')
d=sol['d']; r=sol['r']; q=sol['q']
P=158.4; T=168
net=pp.from_json('network.json')
gens=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
hs=pd.read_csv('load_profile.csv')['h'].values
base_total=float(net.load.p_mw.sum()); total_max=float(gens.p_max_mw.sum())
base_loads=net.load.p_mw.copy()
normal=limits.normal_mw.values.astype(float); emergency=limits.emergency_mw.values.astype(float)
n_line=len(net.line); n_trafo=len(net.trafo)

def set_case(net,h,q):
    S=h*base_total+q
    alpha=S/total_max
    net.gen.p_mw=net.gen.max_p_mw*alpha
    net.sgen.p_mw=net.sgen.max_p_mw*alpha
    net.load.p_mw=base_loads*h
    mask=net.load.bus==6
    if mask.any():
        net.load.loc[mask,'p_mw'] += q/mask.sum()

def graph_connected(net):
    G=nx.Graph(); G.add_nodes_from(range(len(net.bus)))
    for _,row in net.line[net.line.in_service].iterrows(): G.add_edge(int(row.from_bus),int(row.to_bus))
    for _,row in net.trafo[net.trafo.in_service].iterrows(): G.add_edge(int(row.hv_bus),int(row.lv_bus))
    return nx.is_connected(G)

# determine connected outage list
outage_list=[]
for typ, table, n in [('line',net.line,n_line),('trafo',net.trafo,n_trafo)]:
    for idx in range(n):
        table.at[idx,'in_service']=False
        conn=graph_connected(net)
        table.at[idx,'in_service']=True
        if conn: outage_list.append((typ,idx))
print('connected outages', len(outage_list))

def check_flows(net, lim, check_out):
    fl=net.res_line.p_from_mw.values.astype(float)
    ft=net.res_trafo.p_hv_mw.values.astype(float)
    vals=np.concatenate([fl,ft])
    margins=lim-np.abs(vals)
    return margins

t0=time.time()
min_margin=1e9; min_info=None; violations=[]
# We'll run base and outages.
for t in range(T):
    h=hs[t]; qv=q[t]
    # base
    set_case(net,h,qv)
    # ensure all in service
    net.line.in_service=True; net.trafo.in_service=True
    pp.rundcpp(net, trafo_model='t', calculate_voltage_angles=True, init='flat')
    margins=check_flows(net, normal, False)
    m=margins.min(); idx=margins.argmin()
    if m<min_margin: min_margin=m; min_info=('base',t+1,idx,m,float(vals:=np.concatenate([net.res_line.p_from_mw.values,net.res_trafo.p_hv_mw.values])[idx]))
    if m < -1e-7:
        violations.append(('base',t+1,idx,m))
    # N-1 connected outages
    for typ, idx in outage_list:
        table=net.line if typ=='line' else net.trafo
        table.at[idx,'in_service']=False
        pp.rundcpp(net, trafo_model='t', calculate_voltage_angles=True, init='flat')
        margins=check_flows(net, emergency, True)
        m=margins.min(); bidx=margins.argmin()
        if m<min_margin:
            vals=np.concatenate([net.res_line.p_from_mw.values,net.res_trafo.p_hv_mw.values])
            min_margin=m; min_info=(typ,idx,t+1,bidx,m,float(vals[bidx]))
        if m < -1e-7:
            violations.append((typ,idx,t+1,bidx,m))
        table.at[idx,'in_service']=True
    if (t+1)%20==0:
        print('verified up to', t+1, 'elapsed', time.time()-t0)
print('done exact verification elapsed', time.time()-t0)
print('min_margin', min_margin, 'info', min_info)
print('num violations (<-1e-7)', len(violations))
if violations[:10]:
    print('first violations', violations[:10])
# also verify storage constraints
C=np.cumsum(d); R=np.cumsum(r)
print('d min max', d.min(), d.max(), 'r min max', r.min(), r.max())
print('q min max', q.min(), q.max())
print('storage max backlog R-C', (R-C).max(), 'min backlog C-R', (C-R).min())
print('C(t-6)-R <=0 violations', sum((np.r_[np.zeros(6), C[:-6]] - R)>1e-7))
print('end diff', C[-1]-R[-1])
# check generator p within max (based on q)
S=hs*base_total+q
alpha=S/total_max
print('alpha max', alpha.max())
