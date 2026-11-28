import pandapower as pp, pandas as pd, numpy as np, networkx as nx
base=pp.from_json('network.json'); UNITS=pd.read_csv('generators.csv')
LIM=pd.read_csv('limits.csv').set_index('branch_id'); branches=list(LIM.index)
L0=base.load.p_mw.sum(); PT=UNITS.p_max_mw.sum()
def make(Pdc,out=None):
    net=pp.from_json('network.json'); tot=L0+Pdc
    net.load.loc[net.load.bus==1,'p_mw']+=Pdc
    net.ext_grid.drop(net.ext_grid.index,inplace=True)
    pp.create_ext_grid(net,bus=12,vm_pu=1.0)
    net.gen['p_mw']=0.0; net.sgen['p_mw']=0.0
    for _,u in UNITS.iterrows():
        p=u.p_max_mw*tot/PT; k,i=u.gen_id.rsplit('_',1); i=int(i)
        if k=='gen': net.gen.at[i,'p_mw']=p
        elif k=='sgen': net.sgen.at[i,'p_mw']=p
        else: pp.create_sgen(net,bus=int(u.bus),p_mw=p)
    if out:
        k,i=out.rsplit('_',1); i=int(i)
        if k=='line': net.line.at[i,'in_service']=False
        else: net.trafo.at[i,'in_service']=False
    return net
def fl(Pdc,out=None):
    net=make(Pdc,out); pp.rundcpp(net)
    f={f'line_{i}':net.res_line.at[i,'p_from_mw'] for i in net.line.index}
    f.update({f'trafo_{i}':net.res_trafo.at[i,'p_hv_mw'] for i in net.trafo.index}); return f
def conn(out):
    g=nx.Graph(); g.add_nodes_from(base.bus.index)
    for i,r in base.line.iterrows():
        if f'line_{i}'!=out: g.add_edge(int(r.from_bus),int(r.to_bus))
    for i,r in base.trafo.iterrows():
        if f'trafo_{i}'!=out: g.add_edge(int(r.hv_bus),int(r.lv_bus))
    return nx.is_connected(g)
# cache all f0,f1
cache={}
for out in [None]+branches:
    if out and not conn(out): continue
    cache[out]=(fl(0.0,out), fl(100.0,out))
def maxratio(Pdc, ret=False):
    worst=(-1,None)
    for out,(f0,f1) in cache.items():
        f=fl(Pdc,out)
        for b in branches:
            lim=LIM.loc[b,'normal_mw'] if out is None else LIM.loc[b,'emergency_mw']
            r=abs(f[b])/lim
            if r>worst[0]: worst=(r,(out,b,f[b],lim))
    return worst
lo,hi=0.0,200.0
for _ in range(60):
    mid=(lo+hi)/2
    if maxratio(mid)[0]>1.0: hi=mid
    else: lo=mid
print('bracket',lo,hi)
w=maxratio(lo)
print(w)
