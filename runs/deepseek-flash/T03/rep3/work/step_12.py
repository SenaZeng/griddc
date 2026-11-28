import pandapower as pp, pandas as pd, numpy as np, networkx as nx, pickle
base = pp.from_json('network.json')
LIM = pd.read_csv('limits.csv').set_index('branch_id')
UNITS = pd.read_csv('generators.csv')
H=1.0; BUS_DC=1; L0=base.load.p_mw.sum()
branches=list(LIM.index)

def solve(mode):
    U = UNITS[UNITS.gen_id!='ext_grid_0'] if mode=='B' else UNITS
    PT = U.p_max_mw.sum()
    def make(Pdc,out=None):
        net = pp.from_json('network.json')
        tot = L0*H+Pdc
        net.load['p_mw']=net.load.p_mw*H
        net.load.loc[net.load.bus==BUS_DC,'p_mw']+=Pdc
        net.ext_grid.drop(net.ext_grid.index, inplace=True)
        pp.create_ext_grid(net,bus=12,vm_pu=1.0)
        net.gen['p_mw']=0.0; net.sgen['p_mw']=0.0
        for _,u in U.iterrows():
            p=u.p_max_mw*tot/PT
            k,i=u.gen_id.rsplit('_',1); i=int(i)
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
        f={f'line_{i}':(net.res_line.at[i,'p_from_mw'] if net.line.at[i,'in_service'] else 0.0) for i in net.line.index}
        f.update({f'trafo_{i}':(net.res_trafo.at[i,'p_hv_mw'] if net.trafo.at[i,'in_service'] else 0.0) for i in net.trafo.index})
        return f
    def conn(out):
        g=nx.Graph(); g.add_nodes_from(base.bus.index)
        for i,r in base.line.iterrows():
            if f'line_{i}'!=out: g.add_edge(int(r.from_bus),int(r.to_bus))
        for i,r in base.trafo.iterrows():
            if f'trafo_{i}'!=out: g.add_edge(int(r.hv_bus),int(r.lv_bus))
        return nx.is_connected(g)
    lo=0.0; hi=np.inf; bind=None
    for out in [None]+branches:
        if out and not conn(out): continue
        f0=fl(0.0,out); f1=fl(100.0,out)
        for b in branches:
            a=f0[b]; k=(f1[b]-f0[b])/100.0
            lim=LIM.loc[b,'normal_mw'] if out is None else LIM.loc[b,'emergency_mw']
            if abs(k)<1e-14:
                if abs(a)>lim+1e-9: return None
                continue
            x=sorted([(-lim-a)/k,(lim-a)/k])
            if x[0]>lo: lo=x[0]; bind=(out,b,'lo')
            if x[1]<hi: hi=x[1]; bind=(out,b,'hi')
    return lo,hi,bind
for m in ['A','B']:
    print(m, solve(m))
