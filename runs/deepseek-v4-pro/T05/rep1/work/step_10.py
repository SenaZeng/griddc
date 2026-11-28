import pandapower as pp
import pandas as pd
import numpy as np
import networkx as nx, time

limits = pd.read_csv('limits.csv')
gens = pd.read_csv('generators.csv')
base_net = pp.from_json('network.json')
L = float(base_net.load.p_mw.sum())
S = float(gens.p_max_mw.sum())
branch_list = [(r.branch_id, int(r.from_bus), int(r.to_bus), float(r.normal_mw), float(r.emergency_mw)) for _,r in limits.iterrows()]
G=nx.Graph(); G.add_nodes_from(range(24))
for bid,fb,tb,n,e in branch_list: G.add_edge(fb,tb)
outage_considered=[]
for bid,fb,tb,n,e in branch_list:
    H=G.copy(); H.remove_edge(fb,tb)
    if nx.is_connected(H): outage_considered.append(bid)

def build_net(Pdc):
    net=pp.from_json('network.json')
    net.gen.in_service=False; net.sgen.in_service=False; net.ext_grid.in_service=False
    alpha=(L+Pdc)/S
    for _,row in gens.iterrows():
        if row.gen_id=='ext_grid_0': continue
        pp.create_sgen(net, bus=int(row.bus), p_mw=float(row.p_max_mw)*alpha, q_mvar=0, name=row.gen_id, in_service=True)
    ext=gens[gens.gen_id=='ext_grid_0'].iloc[0]
    net.ext_grid.loc[0,'in_service']=True; net.ext_grid.loc[0,'bus']=int(ext.bus)
    net.ext_grid.loc[0,'max_p_mw']=float(ext.p_max_mw); net.ext_grid.loc[0,'min_p_mw']=0.0
    pp.create_load(net, bus=2, p_mw=Pdc, q_mvar=0, name='dc', scaling=1.0, in_service=True)
    return net

def bf(net,bid):
    return float(net.res_line.loc[int(bid.split('_')[1]),'p_from_mw']) if bid.startswith('line_') else float(net.res_trafo.loc[int(bid.split('_')[1]),'p_hv_mw'])
def so(net,bid):
    if bid.startswith('line_'): net.line.loc[int(bid.split('_')[1]),'in_service']=False
    else: net.trafo.loc[int(bid.split('_')[1]),'in_service']=False

def check(Pdc):
    net=build_net(Pdc); pp.rundcpp(net, trafo_model='pi', check_connectivity=False, init='flat')
    viol=[]
    for bid,fb,tb,nlim,elim in branch_list:
        f=bf(net,bid)
        if abs(f)>nlim+1e-7: viol.append((bid,None,f,nlim,'normal'))
    for o in outage_considered:
        net2=build_net(Pdc); so(net2,o); pp.rundcpp(net2, trafo_model='pi', check_connectivity=False, init='flat')
        for bid,fb,tb,nlim,elim in branch_list:
            if bid==o: continue
            f=bf(net2,bid)
            if abs(f)>elim+1e-7: viol.append((bid,o,f,elim,'n1'))
    return viol
for P in [106.80738385818337, 106.80738385818337+0.001]:
    t=time.time(); viol=check(P); print('P',P,'time',time.time()-t,'numviol',len(viol)); print(viol[:10])
