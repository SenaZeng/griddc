import pandapower as pp, numpy as np, pandas as pd, json, networkx as nx

with open('dispatch_candidate.json') as f:
    dispatch = json.load(f)
gen_df = pd.read_csv('generators.csv')
limits_df = pd.read_csv('limits.csv')
normal = dict(zip(limits_df['branch_id'], limits_df['normal_mw']))
emerg = dict(zip(limits_df['branch_id'], limits_df['emergency_mw']))

def prepare_net(d, dispatch):
    net = pp.from_json('network.json')
    # set min/max and p for gen/sgen, ext_grid
    for i, row in net.gen.iterrows():
        gid = f'gen_{i}'
        net.gen.at[i,'min_p_mw'] = 0.0
        net.gen.at[i,'max_p_mw'] = float(gen_df.loc[gen_df['gen_id']==gid,'p_max_mw'].iloc[0])
        net.gen.at[i,'p_mw'] = float(dispatch[gid])
    for i, row in net.sgen.iterrows():
        gid = f'sgen_{i}'
        net.sgen.at[i,'min_p_mw'] = 0.0
        net.sgen.at[i,'max_p_mw'] = float(gen_df.loc[gen_df['gen_id']==gid,'p_max_mw'].iloc[0])
        net.sgen.at[i,'p_mw'] = float(dispatch[gid])
    net.ext_grid['min_p_mw'] = 0.0
    net.ext_grid['max_p_mw'] = 197.0
    # add data center load at bus 1
    pp.create_load(net, bus=1, p_mw=float(d), q_mvar=0.0, name='dc')
    return net

d = dispatch_value = 202.3636509548267  # from candidate

# Check base
net = prepare_net(d, dispatch)
pp.rundcpp(net, check_connectivity=False)
print('base success', net._ppc['success'])
print('slack p', net.res_ext_grid.p_mw.values, 'expected ext_grid', dispatch['ext_grid_0'])
print('slack q', net.res_ext_grid.q_mvar.values)
# collect flows
def check_base(net, verbose=False):
    max_viol=0; viol=[]
    for i, row in net.res_line.iterrows():
        bid=f'line_{i}'
        flow=abs(row['p_from_mw'])
        lim=normal[bid]
        if flow>lim+1e-6:
            viol.append((bid,'line',flow,lim)); max_viol=max(max_viol,flow-lim)
    for i, row in net.res_trafo.iterrows():
        bid=f'trafo_{i}'
        flow=abs(row['p_hv_mw'])
        lim=normal[bid]
        if flow>lim+1e-6:
            viol.append((bid,'trafo',flow,lim)); max_viol=max(max_viol,flow-lim)
    if verbose or viol:
        print('base violations', viol)
    return max_viol
print('base max violation', check_base(net, verbose=True))

# N-1 checks
orig_branches=[]
for i in net.line.index:
    orig_branches.append({'id':f'line_{i}','f':int(net.line.at[i,'from_bus']),'t':int(net.line.at[i,'to_bus']),'type':'line'})
for i in net.trafo.index:
    orig_branches.append({'id':f'trafo_{i}','f':int(net.trafo.at[i,'hv_bus']),'t':int(net.trafo.at[i,'lv_bus']),'type':'trafo'})

# connectivity skip
G=nx.MultiGraph()
for idx,b in enumerate(orig_branches):
    G.add_edge(b['f'], b['t'], key=idx)
skip=[]
for idx,b in enumerate(orig_branches):
    Gc=nx.MultiGraph(); Gc.add_nodes_from(G.nodes())
    for j,bb in enumerate(orig_branches):
        if j!=idx: Gc.add_edge(bb['f'],bb['t'],key=j)
    if not nx.is_connected(Gc): skip.append(idx)
print('skip', [orig_branches[i]['id'] for i in skip])

total_viol=[]
for idx,b in enumerate(orig_branches):
    if idx in skip: continue
    bid=b['id']
    net = prepare_net(d, dispatch)
    if b['type']=='line':
        net.line.loc[int(bid.split('_')[1]),'in_service']=False
    else:
        net.trafo.loc[int(bid.split('_')[1]),'in_service']=False
    try:
        pp.rundcpp(net, check_connectivity=False)
        if not net._ppc['success']:
            print('pf not success', bid, net._ppc['success'])
    except Exception as e:
        print('pf exception', bid, e)
        continue
    # compare flows of in-service branches
    for i, row in net.res_line.iterrows():
        if not net.line.at[i,'in_service']: continue
        flow=abs(row['p_from_mw']); lim=emerg[f'line_{i}']
        if flow>lim+1e-6:
            total_viol.append((bid, f'line_{i}', flow, lim))
    for i, row in net.res_trafo.iterrows():
        if not net.trafo.at[i,'in_service']: continue
        flow=abs(row['p_hv_mw']); lim=emerg[f'trafo_{i}']
        if flow>lim+1e-6:
            total_viol.append((bid, f'trafo_{i}', flow, lim))
print('total N-1 violations', len(total_viol))
for v in total_viol[:30]:
    print(v)
print('done')
