import pandapower as pp, numpy as np, pandas as pd, copy, networkx as nx, pickle, json
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
P = gens.p_max_mw.sum()
L = net.load.p_mw.sum()

def set_dispatch(net, S):
    for e in ['gen','sgen','ext_grid']:
        net[e].p_mw = 0.0
    for _,r in gens.iterrows():
        parts = r.gen_id.split('_'); i=int(parts[-1]); kind='_'.join(parts[:-1])
        net[kind].at[i,'p_mw'] = r.p_max_mw/P*S

def get_flows(net):
    pp.rundcpp(net)
    return np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])

# branch list order: lines 0..32 then trafos 0..4 -> matches limits.csv order? check
bids = ['line_%d'%i for i in range(len(net.line))] + ['trafo_%d'%i for i in range(len(net.trafo))]
assert list(lim.branch_id)==bids, (list(lim.branch_id), bids)

def connected(net, skip):
    G = nx.Graph()
    G.add_nodes_from(net.bus.index)
    for i,r in net.line.iterrows():
        e='line_%d'%i
        if r.in_service and e!=skip: G.add_edge(r.from_bus, r.to_bus)
    for i,r in net.trafo.iterrows():
        e='trafo_%d'%i
        if r.in_service and e!=skip: G.add_edge(r.hv_bus, r.lv_bus)
    return nx.number_connected_components(G)==1

results = {}
# base (no outage)
cases = [None]+bids
coeff = {}
for skip in cases:
    n = copy.deepcopy(net)
    if skip is not None:
        if not connected(net, skip):
            print('skip (disconnected):', skip); continue
        kind,idx = skip.split('_'); n[kind].at[int(idx),'in_service']=False
    nA = copy.deepcopy(n); set_dispatch(nA,L); f0=get_flows(nA)
    nB = copy.deepcopy(n); set_dispatch(nB,L+1.0); pp.create_load(nB,1,p_mw=1.0); f1=get_flows(nB)
    keep = [i for i,b in enumerate(bids) if b!=skip]
    coeff[skip] = (f0[keep], f1[keep]-f0[keep], [bids[i] for i in keep])
pickle.dump(coeff, open('coeff.pkl','wb'))

print('normal:'); f0,d,_ = coeff[None]
nk = lim.set_index('branch_id')
Dmax = np.inf; arg=None
for b,a,ls in zip(ls:=coeff[None][2], f0, d):
    nrm = nk.loc[b,'normal_mw']
    # -nrm <= a + D*dd <= nrm
    cands=[]
    if abs(dd:=d[ls.index(b)])<1e-12:
        if abs(a)>nrm+1e-9: print('infeasible at D=0', b)
    else:
        cands=[(-nrm-a)/dd, (nrm-a)/dd]
        Dmax_c=max(cands)
        if Dmax_c<Dmax: Dmax=Dmax_c; arg=('normal',b,a,dd)
print('Dmax from normal', Dmax, arg)
