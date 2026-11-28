import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
Ltot = net.load.p_mw.sum()
SumPmax = gens.p_max_mw.sum()

def set_dispatch(net, S):
    for _, g in gens.iterrows():
        gid = g.gen_id
        p = g.p_max_mw * S / SumPmax
        if gid.startswith('gen_'):
            net.gen.at[int(gid.split('_')[1]),'p_mw'] = p
        elif gid.startswith('sgen_'):
            net.sgen.at[int(gid.split('_')[1]),'p_mw'] = p

dc_idx = pp.create_load(net, bus=7, p_mw=0.0, q_mvar=0.0)
branches = []
for _, r in limits.iterrows():
    typ, idx = r.branch_id.split('_'); idx=int(idx)
    branches.append((typ, idx, r.normal_mw, r.emergency_mw))

def run_flows(net, h, x):
    net.load.scaling = h
    net.load.at[dc_idx,'scaling'] = 1.0
    net.load.at[dc_idx,'p_mw'] = x
    set_dispatch(net, h*Ltot + x)
    pp.rundcpp(net)
    return np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])

def connected(net):
    G = nx.Graph(); G.add_nodes_from(net.bus.index)
    for _, l in net.line[net.line.in_service].iterrows(): G.add_edge(l.from_bus, l.to_bus)
    for _, t in net.trafo[net.trafo.in_service].iterrows(): G.add_edge(t.hv_bus, t.lv_bus)
    return nx.is_connected(G)

assert connected(net)
scenarios = [('base', None, None)] + [('N-1', t, i) for t,i,_,_ in branches]
A=[]; B=[]; meta=[]
for name, typ, idx in scenarios:
    if typ is not None:
        tab = net.line if typ=='line' else net.trafo
        tab.at[idx,'in_service'] = False
    ok = connected(net)
    if ok:
        a = run_flows(net,1.0,0.0); b = run_flows(net,0.0,1.0)
        fchk = run_flows(net,0.8,100.0)
        mask = np.ones(len(branches), bool)
        if typ is not None:
            j = [k for k,(t2,i2,_,_) in enumerate(branches) if t2==typ and i2==idx][0]
            mask[j]=False
        err = np.max(np.abs((fchk-(0.8*a+100.0*b))[mask]))
        assert err < 1e-6, err
        A.append(a); B.append(b); meta.append((name,typ,idx))
    else:
        print('SKIPPED islanding:', typ, idx)
    if typ is not None:
        tab.at[idx,'in_service'] = True

A=np.array(A); B=np.array(B)
np.savez('coef.npz', A=A, B=B)
json.dump({'meta':meta,'branches':branches}, open('meta.json','w'))
print('scenarios kept:', len(meta), 'of', len(scenarios), 'branches:', A.shape[1])
print('max |b|:', np.abs(B).max())