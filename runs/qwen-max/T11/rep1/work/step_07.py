import pandapower as pp, pandas as pd, numpy as np, networkx as nx, time, json

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv')
z = np.load('coef.npz'); plan = np.load('plan.npz')
h=z['h']; load_bus=z['load_bus']; G=z['G']; Gtot=G.sum(); Lsum=load_bus.sum()
d=plan['d']; r=plan['r']; T=len(h); P=158.4
Pdc = P - d + r
branches=[(b.split('_')[0], int(b.split('_')[1])) for b in lim.branch_id]
cu=z['cases_u']; cv=z['cases_v']; cL=z['cases_L']; cm=z['cases_mask']

# map csv gens to net elements
gen_rows = gens[gens.gen_id.str.startswith('gen_')]
sgen_rows = gens[gens.gen_id.str.startswith('sgen_')]
for i,(_,row) in enumerate(gen_rows.iterrows()):
    assert int(net.gen.at[i,'bus'])==int(row.bus)
for i,(_,row) in enumerate(sgen_rows.iterrows()):
    assert int(net.sgen.at[i,'bus'])==int(row.bus)
gmax = gen_rows.p_max_mw.values; smax = sgen_rows.p_max_mw.values

net2 = pp.from_json('network.json')
net2.load['scaling'] = 1.0
dc_load = pp.create_load(net2, bus=6, p_mw=P)

def flows(n):
    f=np.zeros(len(branches))
    for k,(typ,idx) in enumerate(branches):
        f[k]= n.res_line.at[idx,'p_from_mw'] if typ=='line' else n.res_trafo.at[idx,'p_hv_mw']
    return f

t0=time.time()
maxviol=-1e9; maxmodeldiff=0; worst=None
ncase=len(cu)
for t in range(T):
    W = h[t]*Lsum + Pdc[t]
    net2.load['p_mw'] = h[t]*load_bus
    net2.load.at[dc_load,'p_mw'] = Pdc[t]
    net2.gen['p_mw'] = gmax*W/Gtot
    net2.sgen['p_mw'] = smax*W/Gtot
    for ci in range(ncase):
        if ci>0:
            typ,idx = branches[ci-1]
            if typ=='line': net2.line.at[idx,'in_service']=False
            else: net2.trafo.at[idx,'in_service']=False
        pp.rundcpp(net2)
        f = flows(net2)
        pred = h[t]*cu[ci] + Pdc[t]*cv[ci]
        maxmodeldiff = max(maxmodeldiff, np.abs(f-pred)[cm[ci]].max())
        viol = (np.abs(f)-cL[ci])[cm[ci]]
        mv = viol.max()
        if mv>maxviol: maxviol=mv; worst=(t+1,ci)
        if ci>0:
            typ,idx = branches[ci-1]
            if typ=='line': net2.line.at[idx,'in_service']=True
            else: net2.trafo.at[idx,'in_service']=True
print('time', time.time()-t0)
print('max model diff', maxmodeldiff)
print('max limit violation', maxviol, 'at', worst)