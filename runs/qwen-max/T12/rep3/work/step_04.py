import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json

net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv')
task = json.load(open('task.json'))
P = task['P']; T = task['hours']; rho = task['rho']; D = task['D']; dcbus = task['bus']

base_load = net0.load.p_mw.copy().values
Lbase = base_load.sum()
sumcap = gens.p_max_mw.sum()
print('Lbase', Lbase, 'sumcap', sumcap)

branches = []
for bid in lim.branch_id:
    typ, idx = bid.split('_'); idx=int(idx)
    branches.append((typ, idx))

def set_dispatch(net, h, x):
    L = h*Lbase + x
    net.load.p_mw = base_load*h
    net.load.q_mvar = 0.0
    # data center load: use a dedicated load
    if 'dc' not in net.load.name.values:
        pp.create_load(net, bus=dcbus, p_mw=x, q_mvar=0.0, name='dc')
    else:
        net.load.loc[net.load.name=='dc','p_mw'] = x
    share = L/sumcap
    for _,row in gens.iterrows():
        typ, idx = row.gen_id.split('_'); idx=int(idx)
        if typ=='gen':
            net.gen.loc[idx,'p_mw'] = row.p_max_mw*share
        elif typ=='sgen':
            net.sgen.loc[idx,'p_mw'] = row.p_max_mw*share
        elif typ=='ext_grid':
            pass # slack picks residual
    return L

def flows(net):
    pp.rundcpp(net)
    f=[]
    for typ,idx in branches:
        if typ=='line':
            f.append(net.res_line.loc[idx,'p_from_mw'])
        else:
            f.append(net.res_trafo.loc[idx,'p_hv_mw'])
    return np.array(f)

def connected(out=None):
    G=nx.Graph(); G.add_nodes_from(net0.bus.index)
    for i,r in net0.line.iterrows():
        if out==('line',i) or not r.in_service: continue
        G.add_edge(r.from_bus, r.to_bus)
    for i,r in net0.trafo.iterrows():
        if out==('trafo',i) or not r.in_service: continue
        G.add_edge(r.hv_bus, r.lv_bus)
    return nx.is_connected(G)

scenarios = [None]+[b for b in branches if connected(b)]
print('n scenarios', len(scenarios), 'excluded:', [b for b in branches if not connected(b)])

A=[]; B=[]; G0=[]
for out in scenarios:
    vals=[]
    for (h,x) in [(0.0,0.0),(1.0,0.0),(0.0,1.0)]:
        net = pp.from_json('network.json')
        set_dispatch(net,h,x)
        if out is not None:
            typ,idx=out
            if typ=='line': net.line.loc[idx,'in_service']=False
            else: net.trafo.loc[idx,'in_service']=False
        vals.append(flows(net))
    g0,a1,b1 = vals
    A.append(a1-g0); B.append(b1-g0); G0.append(g0)
A=np.array(A); B=np.array(B); G0=np.array(G0)
print('max |gamma| (should be ~0):', np.abs(G0).max())

# verify linearity at random point with an outage
net = pp.from_json('network.json')
h,x = 0.73, 200.0
set_dispatch(net,h,x)
net.line.loc[5,'in_service']=False
fd = flows(net)
k = scenarios.index(('line',5))
fp = G0[k]+A[k]*h+B[k]*x
print('linearity check max err:', np.abs(fd-fp).max())
np.savez('coef.npz', A=A, B=B, G0=G0, scenarios=np.array([str(s) for s in scenarios]))