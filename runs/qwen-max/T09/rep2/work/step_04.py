import pandapower as pp, numpy as np, pandas as pd, json

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv')
h = prof['h'].values; T=len(h)
total_pmax = gens.p_max_mw.sum()
Ltot = net.load.p_mw.sum()
base_load = net.load.groupby('bus').p_mw.sum()

# map generator rows to gen/sgen tables by bus & pmax matching
gen_share = gens.groupby('bus').p_max_mw.sum()/total_pmax

def set_dispatch(net, hval, dc):
    tot = hval*Ltot + dc
    net.load.p_mw = net.load.bus.map(base_load).fillna(0).values * hval
    # gen table: match by bus and max? net.gen has p_mw originally; use generators.csv rows gen_*
    for _,row in gens.iterrows():
        gid, bus, pmax = row.gen_id, row.bus, row.p_max_mw
        out = pmax/total_pmax*tot
        if gid.startswith('gen_'):
            idx = int(gid.split('_')[1]); net.gen.at[idx,'p_mw']=out
            assert net.gen.at[idx,'bus']==bus
        elif gid.startswith('sgen_'):
            idx = int(gid.split('_')[1]); net.sgen.at[idx,'p_mw']=out
            assert net.sgen.at[idx,'bus']==bus
        # ext_grid: slack, residual handles it
    # dc load
    if 'dc' in net.load.name.values:
        net.load.loc[net.load.name=='dc','p_mw']=dc
    else:
        pp.create_load(net, bus=0, p_mw=dc, q_mvar=0, name='dc')

def flows(net):
    pp.rundcpp(net)
    f = {}
    for i in net.line.index:
        f[f'line_{i}'] = net.res_line.at[i,'p_from_mw']
    for i in net.trafo.index:
        f[f'trafo_{i}'] = net.res_trafo.at[i,'p_hv_mw']
    return f

set_dispatch(net, 1.0, 0.0)
fa = flows(net)
set_dispatch(net, 0.0, 1.0)
fb = flows(net)
# verify superposition
set_dispatch(net, 0.7, 50.0)
ft = flows(net)
err = max(abs(ft[k]-(0.7*fa[k]+50*fb[k])) for k in fa)
print("superposition err", err)
# check ext_grid injection matches rule A
print("ext_grid p", net.res_ext_grid.p_mw.values, "expected", gen_share.get(12,0)*(0.7*Ltot+50))

branches = limits.branch_id.tolist()
a = np.array([fa[b] for b in branches])
b = np.array([fb[b] for b in branches])
lim = limits.normal_mw.values
np.savez('sens.npz', a=a, b=b, lim=lim, h=h, branches=np.array(branches))
print(pd.DataFrame({'branch':branches,'a':a,'b':b,'lim':lim}).to_string())