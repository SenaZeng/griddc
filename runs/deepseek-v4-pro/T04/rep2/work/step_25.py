import pandapower as pp, numpy as np, pandas as pd, copy, networkx as nx, warnings, json
warnings.filterwarnings('ignore')
np.set_printoptions(suppress=True)

net=pp.from_json('network.json')
gens=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
d=np.load('lp_result.npz')
g=d['x'][:len(gens)]
x=d['x'][len(gens)]
pmax=gens.p_max_mw.values
total_load=float(d['total_load'])
print('value', x, 'sum g', g.sum(), 'target', total_load+x)
ext_mask=(gens.gen_id=='ext_grid_0').values
print('ext_grid g', g[ext_mask])

dispatch={row.gen_id: float(g[i]) for i,row in gens.iterrows()}

def run_scenario(net_base, m_out=None):
    netc=copy.deepcopy(net_base)
    netc.load.drop(netc.load.index, inplace=True)
    netc.sgen.drop(netc.sgen.index, inplace=True)
    netc.gen.drop(netc.gen.index, inplace=True)
    loads=net_base.load.groupby('bus').p_mw.sum().reindex(range(net_base.bus.shape[0]), fill_value=0).values
    for i,val in enumerate(loads):
        pp.create_load(netc, i, p_mw=float(val), q_mvar=0, name=f'L{i}')
    pp.create_load(netc, 1, p_mw=float(x), q_mvar=0, name='dc')
    for i,row in gens.iterrows():
        if row.gen_id=='ext_grid_0':
            continue
        pp.create_sgen(netc, int(row.bus), p_mw=float(g[i]), q_mvar=0, name=row.gen_id)
    if m_out is not None:
        if m_out < len(netc.line):
            netc.line.loc[m_out,'in_service']=False
        else:
            netc.trafo.loc[m_out-len(netc.line),'in_service']=False
    pp.rundcpp(netc, check_connectivity=False, init='flat')
    flows=[]; ids=[]
    for idx in netc.res_line.index:
        if netc.line.loc[idx,'in_service']:
            flows.append(netc.res_line.loc[idx,'p_from_mw']); ids.append(f'line_{idx}')
    for idx in netc.res_trafo.index:
        if netc.trafo.loc[idx,'in_service']:
            flows.append(netc.res_trafo.loc[idx,'p_hv_mw']); ids.append(f'trafo_{idx}')
    ext=float(netc.res_ext_grid.p_mw.iloc[0])
    return ids, np.array(flows), ext

# base
ids, flows, ext=run_scenario(net, None)
print('base ext', ext, 'expected', dispatch['ext_grid_0'])
lim_norm={r.branch_id:r.normal_mw for _,r in limits.iterrows()}
print('base max margin', max([abs(f)-lim_norm[id] for id,f in zip(ids,flows)]))
base_viol=[(id,f,lim_norm[id]) for id,f in zip(ids,flows) if abs(f)>lim_norm[id]+1e-6]
print('base viol', base_viol)

viol=[]
for m in range(len(limits)):
    G=nx.Graph(); G.add_nodes_from(range(24))
    for b in range(len(limits)):
        if b==m: continue
        G.add_edge(int(limits.from_bus[b]), int(limits.to_bus[b]))
    if not nx.is_connected(G):
        continue
    ids, flows, ext=run_scenario(net, m)
    if abs(ext-dispatch['ext_grid_0'])>1e-5:
        print('ext mismatch', m, ext, dispatch['ext_grid_0'])
    for id,f in zip(ids,flows):
        lim=float(limits.loc[limits.branch_id==id,'emergency_mw'].iloc[0])
        if abs(f)>lim+1e-6:
            viol.append((m,id,f,lim))
            print('VIOL', m, id, f, lim)
print('viol count', len(viol))
print('done')
