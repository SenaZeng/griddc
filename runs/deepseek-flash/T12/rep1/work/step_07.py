import pandapower as pp, numpy as np, pandas as pd, json
net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); lims = pd.read_csv('limits.csv')
nb = len(net0.bus)
pmax = {b:0.0 for b in range(nb)}
for r in gens.itertuples():
    pmax[r.bus] = pmax.get(r.bus,0.0)+r.p_max_mw
tot = sum(gens.p_max_mw)
ratio = np.array([pmax[b]/tot for b in range(nb)])
lbase = np.zeros(nb)
for r in net0.load.itertuples(): lbase[r.bus]+=r.p_mw
L = lbase.sum(); print('L',L)

def flows(x, out=None):
    net = pp.from_json('network.json')
    net.load['p_mw']=0.0; net.gen['p_mw']=0.0; net.sgen['p_mw']=0.0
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

xA = ratio*L - lbase
xB = ratio*(L+1) - lbase - np.eye(nb)[7]
fA, sA = flows(xA); fB, sB = flows(xB)
print('slack',sA,sB)
print('fA', np.round(fA,3))
print('fB', np.round(fB,3))
np.save('fA.npy',fA); np.save('fB.npy',fB)
# check linearity with another point h=0.5, p=0.3
h=0.5; p=0.3
xC = ratio*(h*L+p) - h*lbase - p*np.eye(nb)[7]
fC, sC = flows(xC)
print('lin err', np.nanmax(np.abs(fC - (fA*(h*L+p)/(L)) )))
alpha = fA
beta = fB-fA
pred = alpha*h + beta*p
print('err2', np.nanmax(np.abs(fC-pred)))