import json, numpy as np, pandas as pd, pandapower as pp, networkx as nx
net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv').set_index('branch_id')
limits.loc['line_17','normal_mw']=460.121
limits.loc['line_17','emergency_mw']=552.145
L = net0.load.p_mw.sum(); Gtot = gens.p_max_mw.sum()
branches=[(b, b.split('_')[0], int(b.split('_')[1])) for b in limits.index]

def build(P):
    net = pp.from_json('network.json')
    net.gen = net.gen.iloc[0:0]; net.sgen = net.sgen.iloc[0:0]
    for _,r in gens.iterrows():
        pp.create_sgen(net,bus=int(r.bus),p_mw=r.p_max_mw*(L+P)/Gtot,q_mvar=0.0)
    pp.create_load(net,bus=13,p_mw=P,q_mvar=0.0)
    return net

def fl(net):
    pp.rundcpp(net)
    f={}
    for b,t,i in branches:
        if t=='line' and net.line.at[i,'in_service']: f[b]=net.res_line.at[i,'p_from_mw']
        if t=='trafo' and net.trafo.at[i,'in_service']: f[b]=net.res_trafo.at[i,'p_hv_mw']
    return f

def conn(net):
    g=nx.Graph(); g.add_nodes_from(net.bus.index)
    for _,r in net.line[net.line.in_service].iterrows(): g.add_edge(r.from_bus,r.to_bus)
    for _,r in net.trafo[net.trafo.in_service].iterrows(): g.add_edge(r.hv_bus,r.lv_bus)
    return nx.is_connected(g)

P = json.load(open('answer.json'))['value']
print('P =', P)
worst=[]
f = fl(build(P))
for b,v in f.items():
    worst.append((abs(v)/limits.at[b,'normal_mw'], 'normal', b, v))
for b,t,i in branches:
    net=build(P)
    if t=='line': net.line.at[i,'in_service']=False
    else: net.trafo.at[i,'in_service']=False
    if not conn(net): continue
    fc=fl(net)
    for bb,v in fc.items():
        worst.append((abs(v)/limits.at[bb,'emergency_mw'], 'N-1:'+b, bb, v))
worst.sort(reverse=True)
for w in worst[:6]: print(w)
print('max ratio:', worst[0][0])
# check slightly above P violates
f2 = fl(build(P+0.01))
print('line_9 at P+0.01:', f2['line_9'], 'limit', limits.at['line_9','normal_mw'])
# gen limits check
print('total gen =', (L+P), '<= Gtot', Gtot)