import pandapower as pp, pandas as pd, numpy as np, time

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv')
z = np.load('coef.npz'); plan = np.load('plan.npz')
h=z['h']; load_bus=z['load_bus']; Gtot=z['G'].sum(); Lsum=load_bus.sum()
d=plan['d']; r=plan['r']; T=len(h); P=158.4
Pdc = P - d + r
branches=[(b.split('_')[0], int(b.split('_')[1])) for b in lim.branch_id]
cu=z['cases_u']; cv=z['cases_v']; cL=z['cases_L']; cm=z['cases_mask']

gen_rows = gens[gens.gen_id.str.startswith('gen_')]
sgen_rows = gens[gens.gen_id.str.startswith('sgen_')]
gmax = gen_rows.p_max_mw.values; smax = sgen_rows.p_max_mw.values

net2 = pp.from_json('network.json')
net2.load['scaling'] = 1.0
orig_load_idx = net2.load.index.values
orig_load_bus = net2.load.bus.values.astype(int)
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
    net2.load.loc[orig_load_idx,'p_mw'] = h[t]*load_bus[orig_load_bus]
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
print('max limit violation', maxviol, 'at (hour, case)', worst)

# final compliance checks
C=np.cumsum(d); R=np.cumsum(r)
checks = {
 'd bounds': bool((d>=-1e-9).all() and (d<=0.3*P+1e-9).all()),
 'r bounds': bool((r>=-1e-9).all() and (r<=0.15*P+1e-9).all()),
 'Pdc>=0': bool((Pdc>=0).all()),
 'R<=C': bool((R<=C+1e-9).all()),
 'C(t-6)<=R': bool(all(R[t] >= (C[t-6] if t>=6 else 0)-1e-9 for t in range(T))),
 'R(T)=C(T)': abs(R[-1]-C[-1])<1e-7,
 'sum d': float(d.sum()),
}
print(checks)