import pandapower as pp, numpy as np, pandas as pd, copy, networkx as nx
net = pp.from_json('network.json'); gens=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv').set_index('branch_id')
P=gens.p_max_mw.sum(); L=net.load.p_mw.sum()
bids=['line_%d'%i for i in range(len(net.line))]+['trafo_%d'%i for i in range(len(net.trafo))]
def set_dispatch(n,S):
    for e in ['gen','sgen','ext_grid']: n[e].p_mw=0.0
    for _,r in gens.iterrows():
        p=r.gen_id.split('_'); i=int(p[-1]); n['_'.join(p[:-1])].at[i,'p_mw']=r.p_max_mw/P*S
def conn(skip):
    G=nx.Graph(); G.add_nodes_from(net.bus.index)
    for i,r in net.line.iterrows():
        if 'line_%d'%i!=skip: G.add_edge(r.from_bus,r.to_bus)
    for i,r in net.trafo.iterrows():
        if 'trafo_%d'%i!=skip: G.add_edge(r.hv_bus,r.lv_bus)
    return nx.number_connected_components(G)==1
def flows(skip,D,Dbus=1):
    n=copy.deepcopy(net)
    if skip: k,i=skip.split('_'); n[k].at[int(i),'in_service']=False
    set_dispatch(n,L+D); pp.create_load(n,Dbus,p_mw=D); pp.rundcpp(n)
    return dict(zip(bids,np.concatenate([n.res_line.p_from_mw.values,n.res_trafo.p_hv_mw.values])))
def dmax(Dbus):
    best=np.inf; arg=None
    cases=[None]+[b for b in bids if conn(b)]
    for skip in cases:
        f0=flows(skip,0.0,Dbus); f1=flows(skip,1.0,Dbus)
        for b in f0:
            if b==skip: continue
            l = lim.loc[b,'normal_mw'] if skip is None else lim.loc[b,'emergency_mw']
            a=f0[b]; dd=f1[b]-a
            c = np.inf if abs(dd)<1e-12 else max((-l-a)/dd,(l-a)/dd)
            if c<best: best=c; arg=(skip,b,a,dd,l)
    return best,arg
print('bus1', dmax(1))
print('bus0', dmax(0))
