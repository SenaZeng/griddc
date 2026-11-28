src = r'''
import pandapower as pp, numpy as np, pandas as pd, networkx as nx, json, copy, pickle

net0 = pp.from_json('network.json')
gen = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv'); lp = pd.read_csv('load_profile.csv')
P=158.4; T=168
Ptot = gen.p_max_mw.sum()
cap = np.zeros(len(net0.bus))
for _, r in gen.iterrows(): cap[int(r.bus)] += r.p_max_mw
base_load = net0.load.p_mw.values.copy(); Lsum = base_load.sum()

def make_net(L, x, out_branch=None):
    net = copy.deepcopy(net0)
    net.gen.drop(net.gen.index, inplace=True); net.sgen.drop(net.sgen.index, inplace=True)
    net.load['p_mw'] = base_load * (L/Lsum)
    for b in range(len(net.bus)):
        if cap[b] > 0: pp.create_sgen(net, b, p_mw=cap[b]/Ptot*(L+x))
    pp.create_load(net, 6, p_mw=x, name='dc')
    if out_branch is not None:
        typ,k = out_branch
        if typ=='line': net.line.at[k,'in_service']=False
        else: net.trafo.at[k,'in_service']=False
    return net

def flows(L,x,out=None):
    net = make_net(L,x,out); pp.rundcpp(net)
    f = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
    return f

NB = len(lim)
def coeffs(out=None):
    f00 = flows(0,0,out); f10 = flows(1,0,out); f01 = flows(0,1,out)
    return f00, f10-f00, f01-f00

# topology list
topos = {'base': None}
lim_normal = lim.normal_mw.values.copy(); lim_emerg = lim.emergency_mw.values.copy()
for _,r in lim.iterrows():
    bid = r.branch_id; typ='line' if bid.startswith('line') else 'trafo'; k=int(bid.split('_')[1])
    G=nx.MultiGraph()
    for i,rr in net0.line.iterrows(): G.add_edge(int(rr.from_bus),int(rr.to_bus),key=('line',i))
    for i,rr in net0.trafo.iterrows(): G.add_edge(int(rr.hv_bus),int(rr.lv_bus),key=('trafo',i))
    G.remove_edge(int(r.from_bus),int(r.to_bus),key=(typ,k))
    if not nx.is_connected(nx.Graph(G)):
        print('skip islanding', bid); continue
    topos[bid] = (typ,k)

res = {}
for name,out in topos.items():
    c0,cL,cx = coeffs(out)
    res[name] = dict(c0=c0,cL=cL,cx=cx)
    # sanity linearity check
    Lchk, xchk = 1500., 90.
    fchk = flows(Lchk,xchk,out)
    pred = c0 + cL*Lchk + cx*xchk
    err = np.max(np.abs(fchk-pred))
    if err>1e-6: print('LINEARITY FAIL',name,err)
print('topologies', len(res))
pickle.dump(dict(res=res, topos=topos, Lsum=Lsum, P=P), open('coef.pkl','wb'))
'''
open('coef.py','w').write(src); exec(compile(src,'coef.py','exec'))
