import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json

net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
task = json.load(open('task.json'))
dcbus = task['bus']
base_load = net0.load.p_mw.copy().values
Lbase = base_load.sum(); sumcap = gens.p_max_mw.sum()
branches = [(b.split('_')[0], int(b.split('_')[1])) for b in lim.branch_id]

def set_dispatch(net, h, x):
    L = h*Lbase + x
    net.load.p_mw = base_load*h
    net.load.q_mvar = 0.0
    if 'dc' not in net.load.name.values:
        pp.create_load(net, bus=dcbus, p_mw=x, q_mvar=0.0, name='dc')
    else:
        net.load.loc[net.load.name=='dc','p_mw'] = x
    share = L/sumcap
    for _,row in gens.iterrows():
        typ, idx = row.gen_id.rsplit('_',1); idx=int(idx)
        if typ=='gen': net.gen.loc[idx,'p_mw'] = row.p_max_mw*share
        elif typ=='sgen': net.sgen.loc[idx,'p_mw'] = row.p_max_mw*share
    return L

def flows(net):
    pp.rundcpp(net)
    return np.array([net.res_line.loc[i,'p_from_mw'] if t=='line' else net.res_trafo.loc[i,'p_hv_mw'] for t,i in branches])

def connected(out=None):
    G=nx.Graph(); G.add_nodes_from(net0.bus.index)
    for i,r in net0.line.iterrows():
        if out==('line',i): continue
        G.add_edge(r.from_bus, r.to_bus)
    for i,r in net0.trafo.iterrows():
        if out==('trafo',i): continue
        G.add_edge(r.hv_bus, r.lv_bus)
    return nx.is_connected(G)

scenarios = [None]+[b for b in branches if connected(b)]
A=[];B=[];G0=[]
for out in scenarios:
    vals=[]
    for (h,x) in [(0.0,0.0),(1.0,0.0),(0.0,1.0)]:
        net = pp.from_json('network.json')
        set_dispatch(net,h,x)
        if out is not None:
            t,i=out
            (net.line if t=='line' else net.trafo).loc[i,'in_service']=False
        vals.append(flows(net))
    g0,a1,b1=vals
    A.append(a1-g0);B.append(b1-g0);G0.append(g0)
A=np.array(A);B=np.array(B);G0=np.array(G0)
print('max |gamma|:', np.abs(G0).max())

# linearity checks on a few scenarios
for out,(h,x) in [(('line',5),(0.73,200.0)), (('trafo',1),(0.55,120.0)), (None,(1.0,157.3))]:
    net = pp.from_json('network.json'); set_dispatch(net,h,x)
    if out: 
        t,i=out; (net.line if t=='line' else net.trafo).loc[i,'in_service']=False
    fd=flows(net); k=scenarios.index(out)
    print(out, 'err', np.abs(fd-(G0[k]+A[k]*h+B[k]*x)).max())

np.savez('coef.npz', A=A,B=B,G0=G0, scenarios=np.array([str(s) for s in scenarios]))
print('saved', A.shape)