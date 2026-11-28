import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json, pickle

UNITS = pd.read_csv('generators.csv'); LIM = pd.read_csv('limits.csv')
PMAX_TOT = UNITS.p_max_mw.sum(); H=1.0; BUS_DC=1
L0 = pp.from_json('network.json').load.p_mw.sum()

def make_net(Pdc=0.0, out=None):
    net = pp.from_json('network.json')
    total = L0*H + Pdc
    net.load['p_mw'] = net.load.p_mw*H
    net.load.loc[net.load.bus==BUS_DC,'p_mw'] += Pdc
    net.ext_grid.drop(net.ext_grid.index, inplace=True)
    pp.create_ext_grid(net, bus=12, vm_pu=1.0)
    net.gen['p_mw']=0.0; net.sgen['p_mw']=0.0
    for _, u in UNITS.iterrows():
        p = u.p_max_mw*total/PMAX_TOT
        kind, idx = u.gen_id.rsplit('_',1); idx=int(idx)
        if kind=='gen': net.gen.at[idx,'p_mw']=p
        elif kind=='sgen': net.sgen.at[idx,'p_mw']=p
        else: pp.create_sgen(net, bus=int(u.bus), p_mw=p)
    if out is not None:
        kind, idx = out.rsplit('_',1); idx=int(idx)
        if kind=='line': net.line.at[idx,'in_service']=False
        elif kind=='trafo': net.trafo.at[idx,'in_service']=False
    return net

def flows(Pdc=0.0, out=None):
    net = make_net(Pdc,out); pp.rundcpp(net)
    f={}
    for i in net.line.index:
        f[f'line_{i}'] = net.res_line.at[i,'p_from_mw'] if net.line.at[i,'in_service'] else 0.0
    for i in net.trafo.index:
        f[f'trafo_{i}'] = net.res_trafo.at[i,'p_hv_mw'] if net.trafo.at[i,'in_service'] else 0.0
    return f, net.res_ext_grid.p_mw.sum()

def connected(out):
    net = pp.from_json('network.json')
    g = nx.Graph()
    g.add_nodes_from(net.bus.index)
    for i,r in net.line.iterrows():
        if f'line_{i}'==out: continue
        g.add_edge(int(r.from_bus), int(r.to_bus))
    for i,r in net.trafo.iterrows():
        if f'trafo_{i}'==out: continue
        g.add_edge(int(r.hv_bus), int(r.lv_bus))
    return nx.is_connected(g)

branches = list(LIM.branch_id)
base_f0, res0 = flows(0.0, None)
base_f1, _ = flows(100.0, None)
print('base slack', res0)
# linearity check base
print('max nonlinearity base', max(abs((base_f1[b]-base_f0[b])- (flows(50,None)[0][b]-base_f0[b])*2) for b in branches))
results={}
for out in [None]+branches:
    if out is not None and not connected(out):
        results[out]=('disconnected',)
        continue
    f0,sl = flows(0.0,out); f1,_ = flows(100.0,out)
    f50,_ = flows(50.0,out)
    lin = max(abs((f1[b]-f0[b])*0.5 - (f50[b]-f0[b])) for b in branches)
    results[out]=(f0,f1,lin,sl)
    print(out, 'lin_err=%.2e'%lin, 'slack=%.2e'%sl)
pickle.dump(results, open('res.pkl','wb'))
