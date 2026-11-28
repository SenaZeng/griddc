import pandapower as pp
import pandas as pd
import numpy as np
import copy, networkx as nx, json, os, time

net0 = pp.from_json('network.json')

# Branch order
line_indices = list(net0.line.index)
trafo_indices = list(net0.trafo.index)
branch_ids = [f'line_{i}' for i in line_indices] + [f'trafo_{i}' for i in trafo_indices]
limits = pd.read_csv('limits.csv')
# ensure limits order same as branch_ids
limits['type_idx'] = limits.branch_id.str.split('_').str[0]
limits['idx'] = limits.branch_id.str.split('_').str[1].astype(int)
# build mapping
limit_map = {}
for _,r in limits.iterrows():
    limit_map[r.branch_id] = (r.normal_mw, r.emergency_mw)
normal_lim = np.array([limit_map[b][0] for b in branch_ids])
emerg_lim = np.array([limit_map[b][1] for b in branch_ids])
print('branch_ids', branch_ids)
print('normal_lim', normal_lim)
print('emerg_lim', emerg_lim)

slack = 12
non_slack = [b for b in net0.bus.index if b != slack]
print('non_slack', non_slack, 'n', len(non_slack))

def branch_flows_from_res(net):
    vals = []
    vals.extend(net.res_line.loc[line_indices, 'p_from_mw'].to_numpy(dtype=float))
    vals.extend(net.res_trafo.loc[trafo_indices, 'p_hv_mw'].to_numpy(dtype=float))
    return np.array(vals)

def connected(net):
    G=nx.Graph()
    G.add_nodes_from(net.bus.index)
    for _,l in net.line.iterrows():
        if l.in_service: G.add_edge(int(l.from_bus), int(l.to_bus))
    for _,t in net.trafo.iterrows():
        if t.in_service: G.add_edge(int(t.hv_bus), int(t.lv_bus))
    return nx.is_connected(G)

def ptdf_for_net(net):
    # net should have all loads/sgens/gens disabled, ext_grid at slack
    P = np.zeros((len(branch_ids), len(non_slack)))
    for col,j in enumerate(non_slack):
        # create a gen for injection +1 at j
        gidx = pp.create_gen(net, int(j), p_mw=1.0, max_p_mw=1000.0, min_p_mw=-1000.0, name='ptdf_tmp', vm_pu=1.0)
        pp.rundcpp(net, trafo_model='pi', check_connectivity=False, init='flat')
        # check success?
        P[:, col] = branch_flows_from_res(net)
        net.gen.drop(gidx, inplace=True)
        # maybe clear res? not needed
    return P

# base clean net
def make_clean_base():
    net = copy.deepcopy(net0)
    net.load['p_mw'] = 0.0
    net.load['in_service'] = False
    net.sgen['in_service'] = False
    net.gen['in_service'] = False
    # Ensure only ext_grid remains as active injection/slack
    return net

t0=time.time()
normal_ptdf = ptdf_for_net(make_clean_base())
print('normal ptdf computed shape', normal_ptdf.shape, 'time', time.time()-t0)
print(normal_ptdf)

# contingencies
cont_ptdfs=[]
cont_branch_ids=[]
cont_branch_pos=[]
skipped=[]
for pos,bid in enumerate(branch_ids):
    btyp, idxs = bid.split('_')
    idx = int(idxs)
    net = make_clean_base()
    if btyp=='line':
        net.line.at[idx,'in_service']=False
    else:
        net.trafo.at[idx,'in_service']=False
    if not connected(net):
        skipped.append(bid)
        continue
    P = ptdf_for_net(net)
    cont_ptdfs.append(P)
    cont_branch_ids.append(bid)
    cont_branch_pos.append(pos)
    print('done', bid, 'time', time.time()-t0)
cont_ptdfs=np.array(cont_ptdfs)
print('skipped', skipped)
print('cont_ptdfs shape', cont_ptdfs.shape)
print('cont_branch_ids', cont_branch_ids)

np.savez_compressed('ptdf.npz',
    branch_ids=np.array(branch_ids, dtype=object),
    normal_lim=normal_lim, emerg_lim=emerg_lim,
    slack_bus=np.array(slack), non_slack_buses=np.array(non_slack),
    normal_ptdf=normal_ptdf,
    cont_branch_ids=np.array(cont_branch_ids, dtype=object),
    cont_branch_pos=np.array(cont_branch_pos),
    cont_ptdfs=cont_ptdfs,
    line_indices=np.array(line_indices), trafo_indices=np.array(trafo_indices))
print('saved ptdf.npz')
