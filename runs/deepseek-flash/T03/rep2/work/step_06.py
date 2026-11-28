import pandapower as pp, numpy as np, pandas as pd, copy
def build():
    net = pp.from_json('network.json')
    gens = pd.read_csv('generators.csv')
    L = net.load.p_mw.sum()
    return net, gens, L

def set_dispatch(net, gens, S):
    P = gens.p_max_mw.sum()
    for e in ['gen','sgen','ext_grid']:
        net[e].p_mw = 0.0
    for _,r in gens.iterrows:
        pass
    for _,r in gens.iterrows():
        parts = r.gen_id.split('_'); i = int(parts[-1]); kind = '_'.join(parts[:-1])
        net[kind].at[i,'p_mw'] = r.p_max_mw/P*S
    return net

def flows(net):
    pp.rundcpp(net)
    return np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])

net, gens, L = build()
print('P total',gens.p_max_mw.sum(),'L',L)
nA = copy.deepcopy(net); set_dispatch(nA,gens,L); f0 = flows(nA)
nB = copy.deepcopy(net); set_dispatch(nB,gens,L+1.0); pp.create_load(nB,1,p_mw=1.0); f1 = flows(nB)
d = f1-f0
np.set_printoptions(precision=4, suppress=False, linewidth=200)
print('f0',f0); print('d',d)
print('slack',nA.res_ext_grid.p_mw.values, nB.res_ext_grid.p_mw.values)
print('balance A', nA.res_gen.p_mw.sum()+nA.res_sgen.p_mw.sum()+nA.res_ext_grid.p_mw.sum()-nA.res_load.p_mw.sum())
print('balance B', nB.res_gen.p_mw.sum()+nB.res_sgen.p_mw.sum()+nB.res_ext_grid.p_mw.sum()-nB.res_load.p_mw.sum())
