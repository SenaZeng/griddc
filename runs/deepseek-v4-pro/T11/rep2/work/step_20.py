import pandapower as pp, pandas as pd, numpy as np, networkx as nx, warnings, time, json
warnings.filterwarnings('ignore')
ans=json.load(open('answer.json'))
d=np.array(ans['d'], dtype=float); r=np.array(ans['r'], dtype=float)
P=158.4; T=168
assert len(d)==T and len(r)==T
q=P-d+r
# storage checks
C=np.cumsum(d); R=np.cumsum(r)
print('bounds', d.min(), d.max(), r.min(), r.max())
print('storage R<=C min', (C-R).min(), 'end diff', C[-1]-R[-1])
print('C(t-6)-R <=0 violations', int((np.r_[np.zeros(6), C[:-6]] - R > 1e-7).sum()))

net=pp.from_json('network.json')
gens=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
hs=pd.read_csv('load_profile.csv')['h'].values
base_total=float(net.load.p_mw.sum()); total_max=float(gens.p_max_mw.sum())
base_loads=net.load.p_mw.copy()
normal=limits.normal_mw.values.astype(float); emergency=limits.emergency_mw.values.astype(float)
n_line=len(net.line); n_trafo=len(net.trafo)

def set_case(net,h,qv):
    S=h*base_total+qv
    alpha=S/total_max
    net.gen.p_mw=net.gen.max_p_mw*alpha
    net.sgen.p_mw=net.sgen.max_p_mw*alpha
    net.load.p_mw=base_loads*h
    mask=net.load.bus==6
    if mask.any(): net.load.loc[mask,'p_mw'] += qv/mask.sum()

def graph_connected(net):
    G=nx.Graph(); G.add_nodes_from(range(len(net.bus)))
    for _,row in net.line[net.line.in_service].iterrows(): G.add_edge(int(row.from_bus),int(row.to_bus))
    for _,row in net.trafo[net.trafo.in_service].iterrows(): G.add_edge(int(row.hv_bus),int(row.lv_bus))
    return nx.is_connected(G)

outage_list=[]
for typ, table, n in [('line',net.line,n_line),('trafo',net.trafo,n_trafo)]:
    for idx in range(n):
        table.at[idx,'in_service']=False
        conn=graph_connected(net)
        table.at[idx,'in_service']=True
        if conn: outage_list.append((typ,idx))
print('connected outages', len(outage_list))

def margins_for(net, lim):
    fl=net.res_line.p_from_mw.values.astype(float)
    ft=net.res_trafo.p_hv_mw.values.astype(float)
    return lim-np.abs(np.concatenate([fl,ft]))

t0=time.time(); min_margin=1e9; min_info=None; violations=0
for t in range(T):
    h=hs[t]; qv=q[t]
    set_case(net,h,qv)
    net.line.in_service=True; net.trafo.in_service=True
    pp.rundcpp(net, trafo_model='t', calculate_voltage_angles=True, init='flat')
    marg=margins_for(net, normal); m=marg.min()
    if m<min_margin: min_margin=m; min_info=('base',t+1,int(marg.argmin()),float(m))
    if m < -1e-7: violations+=1; print('base violation', t+1, marg.argmin(), m)
    for typ, idx in outage_list:
        table=net.line if typ=='line' else net.trafo
        table.at[idx,'in_service']=False
        pp.rundcpp(net, trafo_model='t', calculate_voltage_angles=True, init='flat')
        marg=margins_for(net, emergency); m=marg.min()
        if m<min_margin: min_margin=m; min_info=(typ,idx,t+1,int(marg.argmin()),float(m))
        if m < -1e-7:
            violations+=1
            print('N-1 violation', typ,idx,t+1,marg.argmin(),m)
        table.at[idx,'in_service']=True
print('verification elapsed', time.time()-t0)
print('min_margin', min_margin, 'info', min_info)
print('violations', violations)
# Check ext_grid output for a sample vs desired
t=40
h=hs[t]; qv=q[t]; set_case(net,h,qv); net.line.in_service=True; net.trafo.in_service=True
pp.rundcpp(net, trafo_model='t', calculate_voltage_angles=True, init='flat')
S=h*base_total+qv
expected_ext=net.ext_grid.max_p_mw.values[0]*S/total_max
print('ext sample h,q,S,expected,actual', h, qv, S, expected_ext, net.res_ext_grid.p_mw.values[0])
