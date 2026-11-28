import pandapower as pp, numpy as np, json, pandas as pd, warnings, pickle
warnings.filterwarnings('ignore')

net0 = pp.from_json('network.json')
nb = len(net0.bus)
br_ids = [f'line_{i}' for i in range(len(net0.line))] + [f'trafo_{i}' for i in range(len(net0.trafo))]
limits = pd.read_csv('limits.csv').set_index('branch_id')
d = np.load('gen_arrays.npz'); PM=d['PM']; Lb=d['Lb']; S=float(d['S']); Lsum=float(d['Lsum'])
H0 = np.load('H0.npy')
slack_bus = 12
def flows(n):
    return np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])
def setup_net(out_idx=None):
    n = pp.from_json('network.json')
    n.load.drop(n.load.index, inplace=True); n.gen.drop(n.gen.index, inplace=True)
    n.sgen.drop(n.sgen.index, inplace=True); n.shunt.drop(n.shunt.index, inplace=True)
    n.ext_grid.at[n.ext_grid.index[0],'bus'] = slack_bus
    if out_idx is not None:
        if out_idx < len(n.line): n.line.at[out_idx,'in_service'] = False
        else: n.trafo.at[out_idx-len(n.line),'in_service'] = False
    sgen_idx = [pp.create_sgen(n, bus=i, p_mw=0.0) for i in range(nb)]
    load_idx = pp.create_load(n, bus=slack_bus, p_mw=0.0)
    return n, sgen_idx, load_idx
def compute_H(out_idx=None):
    n, sgen_idx, load_idx = setup_net(out_idx)
    H = np.zeros((len(br_ids), nb))
    for i in range(nb):
        n.sgen.loc[sgen_idx,'p_mw']=0.0; n.load.loc[load_idx,'p_mw']=0.0
        if i != slack_bus:
            n.sgen.at[sgen_idx[i],'p_mw']=1.0; n.load.at[load_idx,'p_mw']=1.0
        pp.rundcpp(n)
        H[:,i] = flows(n)
    return H
def coefs(H):
    A = H@PM; B = H@Lb; C = H[:,2]
    return A*(Lsum/S) - B, A/S - C

Hs = {'none': H0}
for k,name in enumerate(br_ids):
    Hs[name] = compute_H(k)
pickle.dump(Hs, open('Hs.pkl','wb'))

cons = []  # (branch, outage, f0, f1, lim)
f0,f1 = coefs(H0)
for b,name in enumerate(br_ids):
    cons.append((name, None, f0[b], f1[b], limits.loc[name,'normal_mw']))
for k,ko in enumerate(br_ids):
    f0k,f1k = coefs(Hs[ko])
    for b,name in enumerate(br_ids):
        if b==k: continue
        cons.append((name, ko, f0k[b], f1k[b], limits.loc[name,'emergency_mw']))
np.save('coefs.npy', np.array([[c[2],c[3],c[4]] for c in cons]))
pickle.dump(cons, open('cons.pkl','wb'))
print('n cons', len(cons))

# bounds on D
bounds=[]
for (name,ko,c0,c1,lim) in cons:
    # |c0+c1*D| <= lim
    if abs(c1) < 1e-12:
        if abs(c0) > lim+1e-9: print('INFEASIBLE at D=0', name, ko, c0, lim)
        continue
    for sgn in (1,-1):
        # sgn*(c0+c1*D) <= lim
        bounds.append(((lim - sgn*c0)/(sgn*c1), name, ko, sgn))
pos = [b for b in bounds if b[0] > 0]
Dmax_bound = min(pos)
print('min upper bound', Dmax_bound)
print('S-Lsum', S-Lsum)
Dmax = min(Dmax_bound[0], S-Lsum)
print('Dmax', Dmax)
