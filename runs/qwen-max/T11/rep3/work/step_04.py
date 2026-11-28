import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json, time

net = pp.from_json('network.json')
limits = pd.read_csv('limits.csv')
gens = pd.read_csv('generators.csv')
nb = len(net.bus)
branches = []
for bid in limits.branch_id:
    typ, idx = bid.split('_'); idx=int(idx)
    branches.append((typ, idx))
nl = len(branches)

def flow_vec(net):
    f = np.zeros(nl)
    for j,(typ,idx) in enumerate(branches):
        if typ=='line':
            f[j] = net.res_line.at[idx,'p_from_mw']
        else:
            f[j] = net.res_trafo.at[idx,'p_hv_mw']
    return f

def sensitivity(net):
    # zero all injections
    net.load.p_mw = 0.0
    net.gen.p_mw = 0.0
    net.sgen.p_mw = 0.0
    # add unit sgens at each bus
    for b in net.bus.index:
        pp.create_sgen(net, bus=b, p_mw=0.0)
    S = np.zeros((nl, nb))
    sg_idx = net.sgen.index[-nb:]
    for b in net.bus.index:
        net.sgen.p_mw = 0.0
        net.sgen.loc[sg_idx[b], 'p_mw'] = 1.0
        pp.rundcpp(net)
        S[:, b] = flow_vec(net)
    return S

t0=time.time()
base = pp.from_json('network.json')
S0 = sensitivity(base)
print('base done', time.time()-t0)

# connectivity graph helper
def connected(out_j):
    g = nx.Graph()
    g.add_nodes_from(net.bus.index)
    for j,(typ,idx) in enumerate(branches):
        if j==out_j: continue
        if typ=='line':
            g.add_edge(int(net.line.at[idx,'from_bus']), int(net.line.at[idx,'to_bus']))
        else:
            g.add_edge(int(net.trafo.at[idx,'hv_bus']), int(net.trafo.at[idx,'lv_bus']))
    return nx.is_connected(g)

Sks = {}
conn = []
for j,(typ,idx) in enumerate(branches):
    if not connected(j):
        conn.append(False); continue
    conn.append(True)
    n2 = pp.from_json('network.json')
    if typ=='line':
        n2.line.at[idx,'in_service']=False
    else:
        n2.trafo.at[idx,'in_service']=False
    Sks[j] = sensitivity(n2)
print('contingencies done', time.time()-t0, 'connected:', sum(conn), '/', nl)
np.savez('sens.npz', S0=S0, conn=np.array(conn),
         **{f'S_{j}':Sks[j] for j in Sks})
print('saved')