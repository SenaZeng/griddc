import pandapower as pp, numpy as np, pandas as pd, json
net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); lims = pd.read_csv('limits.csv')
nb = len(net0.bus)
pmax = {}
for r in gens.itertuples():
    pmax[r.bus] = pmax.get(r.bus,0.0)+r.p_max_mw
tot = sum(gens.p_max_mw)
print('total pmax', tot, 'pmax by bus', pmax)
ratio = {b: pmax[b]/tot for b in range(nb)}
lbase = np.zeros(nb)
for r in net0.load.itertuples(): lbase[r.bus]+=r.p_mw
L = lbase.sum(); print('L',L)

def flows(x, out=None):
    net = pp.from_json('network.json')
    net.load['p_mw']=0.0; net.gen['p_mw']=0.0; net.sgen['p_mw']=0.0
    # add sgen injections
    for b,v in enumerate(x):
        if abs(v)>1e-12:
            pp.create_sgen(net, b, p_mw=float(v), q_mvar=0.0)
    if out is not None:
        kind, idx = out
        if kind=='line': net.line.at[idx,'in_service']=False
        else: net.trafo.at[idx,'in_service']=False
    pp.rundcpp(net)
    f=[]
    for i in net.line.index:
        f.append(net.res_line.at[i,'p_from_mw'] if net.line.at[i,'in_service'] else np.nan)
    for i in net.trafo.index:
        f.append(net.res_trafo.at[i,'p_hv_mw'] if net.trafo.at[i,'in_service'] else np.nan)
    sl = net.res_ext_grid.p_mw.sum()
    return np.array(f,float), sl

xA = np.array([ratio[b]*L - lbase[b] for b in range(nb)])
xB = np.array([ratio[b]*(L+1) - lbase[b] - (1.0 if b==7 else 0.0) for b in range(nb)])
fA, sA = flows(xA); fB, sB = flows(xB)
print('slack',sA,sB, 'sum x', xA.sum(), xB.sum())
print('fA', np.round(fA,3))
print('fB', np.round(fB,3))
np.save('fA.npy',fA); np.save('fB.npy',fB)