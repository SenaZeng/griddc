import pandapower as pp
import pandas as pd
import numpy as np
import networkx as nx, time, json

limits = pd.read_csv('limits.csv')
gens = pd.read_csv('generators.csv')
base_net = pp.from_json('network.json')
L = float(base_net.load.p_mw.sum())
S = float(gens.p_max_mw.sum())
print('L,S,S-L', L, S, S-L)

branch_list = [(r.branch_id, int(r.from_bus), int(r.to_bus), float(r.normal_mw), float(r.emergency_mw)) for _,r in limits.iterrows()]
# MultiGraph for correct connectivity
MG = nx.MultiGraph(); MG.add_nodes_from(range(24))
for bid,fb,tb,n,e in branch_list: MG.add_edge(fb,tb,key=bid)
outage_considered=[]
for bid,fb,tb,n,e in branch_list:
    H=MG.copy(); H.remove_edge(fb,tb,key=bid)
    if nx.is_connected(H): outage_considered.append(bid)
print('outage_considered', len(outage_considered), outage_considered)

def build_net(Pdc):
    net = pp.from_json('network.json')
    net.gen.in_service = False
    net.sgen.in_service = False
    net.ext_grid.in_service = False
    alpha = (L + Pdc)/S
    for _, row in gens.iterrows():
        if row.gen_id == 'ext_grid_0': continue
        pp.create_sgen(net, bus=int(row.bus), p_mw=float(row.p_max_mw)*alpha, q_mvar=0, name=row.gen_id, in_service=True)
    ext = gens[gens.gen_id=='ext_grid_0'].iloc[0]
    net.ext_grid.loc[0, 'in_service'] = True
    net.ext_grid.loc[0, 'bus'] = int(ext.bus)
    net.ext_grid.loc[0, 'max_p_mw'] = float(ext.p_max_mw)
    net.ext_grid.loc[0, 'min_p_mw'] = 0.0
    pp.create_load(net, bus=2, p_mw=Pdc, q_mvar=0, name='dc', scaling=1.0, in_service=True)
    return net

def branch_flow(net, bid):
    if bid.startswith('line_'): return float(net.res_line.loc[int(bid.split('_')[1]), 'p_from_mw'])
    else: return float(net.res_trafo.loc[int(bid.split('_')[1]), 'p_hv_mw'])

def set_outage(net, bid):
    if bid.startswith('line_'): net.line.loc[int(bid.split('_')[1]), 'in_service'] = False
    else: net.trafo.loc[int(bid.split('_')[1]), 'in_service'] = False

def run_case(Pdc, bid_out=None):
    net = build_net(Pdc)
    if bid_out is not None: set_outage(net, bid_out)
    pp.rundcpp(net, check_connectivity=False, init='flat')  # default trafo_model='t'
    flows = {}
    for bid,fb,tb,n,e in branch_list:
        if bid_out is not None and bid == bid_out: continue
        flows[bid] = branch_flow(net, bid)
    return flows

P1=0.0; P2=100.0
t0=time.time()
normal0=run_case(P1); normal1=run_case(P2)
n1_0={}; n1_1={}
for o in outage_considered:
    n1_0[o]=run_case(P1,o); n1_1[o]=run_case(P2,o)
print('time', time.time()-t0)

lower_bounds=[]; upper_bounds=[]; constraints=[]
def add_constraint(name,a,b,lim,outage):
    constraints.append({'branch':name,'outage':outage,'a':a,'b':b,'lim':lim})
    if abs(b)<1e-12:
        if abs(a)>lim+1e-7: print('infeasible constant',name,outage,a,lim)
        return
    if b>0:
        up=(lim-a)/b; lo=-(lim+a)/b
    else:
        up=-(lim+a)/b; lo=(lim-a)/b
    lower_bounds.append(lo); upper_bounds.append(up)

for bid,fb,tb,nlim,elim in branch_list:
    a=normal0[bid]; b=(normal1[bid]-normal0[bid])/(P2-P1)
    add_constraint(bid,a,b,nlim,None)
for o in outage_considered:
    for bid,fb,tb,nlim,elim in branch_list:
        if bid==o: continue
        a=n1_0[o][bid]; b=(n1_1[o][bid]-n1_0[o][bid])/(P2-P1)
        add_constraint(bid,a,b,elim,o)
# gen max upper
add_constraint('__gen_max__',0,1,S-L,None)

max_lower=max(lower_bounds); min_upper=min(upper_bounds)
print('max_lower',max_lower,'min_upper',min_upper)
Pmax=min_upper
print('Pmax default', Pmax)
for c in constraints:
    if abs(c['b'])>1e-12:
        if c['b']>0: up=(c['lim']-c['a'])/c['b']; lo=-(c['lim']+c['a'])/c['b']
        else: up=-(c['lim']+c['a'])/c['b']; lo=(c['lim']-c['a'])/c['b']
        if up - Pmax < 1.0:
            print(f"up={up:.9f} margin={up-Pmax:.6f} branch={c['branch']} outage={c['outage']} a={c['a']:.6f} b={c['b']:.6f} lim={c['lim']}")
