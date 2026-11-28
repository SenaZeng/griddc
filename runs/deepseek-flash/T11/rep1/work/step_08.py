src = r'''
import pandapower as pp, numpy as np, pandas as pd, networkx as nx, json, copy, pickle

net0 = pp.from_json('network.json')
gen = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
lp = pd.read_csv('load_profile.csv')
P = 158.4
T = 168
Ptot = gen.p_max_mw.sum()
print('Ptot', Ptot, 'total load', net0.load.p_mw.sum())
cap = np.zeros(len(net0.bus))
for _, r in gen.iterrows():
    cap[int(r.bus)] += r.p_max_mw
print('cap by bus', cap, cap.sum())

base_load = net0.load.groupby('bus').p_mw.sum().reindex(range(len(net0.bus)), fill_value=0.0).values

def make_net(L, x, out_branch=None):
    net = copy.deepcopy(net0)
    net.gen.drop(net.gen.index, inplace=True)
    net.sgen.drop(net.sgen.index, inplace=True)
    net.load['p_mw'] = base_load * (L / base_load.sum())
    for b in range(len(net.bus)):
        if cap[b] > 0:
            pp.create_sgen(net, b, p_mw=cap[b]/Ptot*(L+x), name='g%d'%b)
    pp.create_load(net, 6, p_mw=x, name='dc')
    if out_branch is not None:
        typ, k = out_branch
        if typ=='line': net.line.at[k,'in_service']=False
        else: net.trafo.at[k,'in_service']=False
    return net

def flows(L, x, out_branch=None):
    net = make_net(L, x, out_branch)
    pp.rundcpp(net)
    f = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
    pext = net.res_ext_grid.p_mw.values.sum()
    return f, pext, net

f,p,net = flows(2858.55, 158.4)
print('ext grid injection', p)
print('flows', np.round(f,3))
'''
open('prep.py','w').write(src)
exec(compile(src,'prep.py','exec'))
