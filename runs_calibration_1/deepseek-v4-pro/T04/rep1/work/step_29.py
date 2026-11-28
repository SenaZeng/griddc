import pandapower as pp, numpy as np, pandas as pd, copy, networkx as nx
from pandapower.pypower.makePTDF import makePTDF
from pandapower.pypower.idx_brch import BR_STATUS

net=pp.from_json('network.json')
# get base ppc
pp.rundcpp(net, check_connectivity=False)
ppc=net['_ppc']; baseMVA=ppc['baseMVA']; bus=ppc['bus']; branch=ppc['branch']; slack=int(net.ext_grid.bus.iloc[0])
n_line=len(net.line); n_trafo=len(net.trafo); n_branch=n_line+n_trafo
# random balanced injection vector (non-slack random, slack balances)
rng=np.random.default_rng(0)
pbus=np.zeros(24)
vals=rng.uniform(-50,50,24)
vals[slack]=0
vals=vals-vals.sum()/24 # not sum zero maybe
# make sum zero: set slack = -sum others
pbus=vals.copy(); pbus[slack]=-vals.sum()
print('sum pbus', pbus.sum())

def get_flow_ppc(net_in, pbus):
    # set injections as loads? Use gen/sgen to create positive injection. But pbus may negative.
    # Use loads for positive consumption (-pbus) and sgens for positive injection.
    net2=copy.deepcopy(net_in)
    # zero all
    net2.load['p_mw']=0.0; net2.load['q_mvar']=0.0
    net2.sgen['p_mw']=0.0; net2.sgen['q_mvar']=0.0
    net2.gen['p_mw']=0.0
    net2.ext_grid['p_mw']=0.0
    for b,val in enumerate(pbus):
        if val>0:
            pp.create_sgen(net2,b,p_mw=float(val),q_mvar=0.0)
        elif val<0:
            pp.create_load(net2,b,p_mw=float(-val),q_mvar=0.0)
    pp.rundcpp(net2, check_connectivity=False)
    return np.r_[net2.res_line.p_from_mw.values, net2.res_trafo.p_hv_mw.values]

# base
f=get_flow_ppc(net, pbus)
H=makePTDF(baseMVA,bus,branch,slack=slack)
print('base diff max', np.max(np.abs(H@pbus-f)))

# a few outages
for k in [0,1,5,12,25,33,37]:
    net2=copy.deepcopy(net)
    if k<n_line:
        net2.line.loc[k,'in_service']=False
    else:
        net2.trafo.loc[k-n_line,'in_service']=False
    # connectivity
    G=nx.Graph()
    for _,r in net2.line.iterrows():
        if r.in_service: G.add_edge(int(r.from_bus), int(r.to_bus))
    for _,r in net2.trafo.iterrows():
        if r.in_service: G.add_edge(int(r.hv_bus), int(r.lv_bus))
    if not nx.is_connected(G):
        print('skip',k); continue
    f=get_flow_ppc(net2, pbus)
    br=branch.copy(); br[k,BR_STATUS]=0
    Hout=makePTDF(baseMVA,bus,br,slack=slack)
    print('outage',k,'diff max', np.max(np.abs(Hout@pbus-f)))