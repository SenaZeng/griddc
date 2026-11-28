import pandapower as pp, numpy as np, pandas as pd, warnings, json
warnings.filterwarnings('ignore')
net0 = pp.from_json('network.json')
br_ids = [f'line_{i}' for i in range(len(net0.line))] + [f'trafo_{i}' for i in range(len(net0.trafo))]
limits = pd.read_csv('limits.csv').set_index('branch_id')
gen = pd.read_csv('generators.csv')
Lb = np.zeros(len(net0.bus))
for _,r in net0.load.iterrows(): Lb[int(r.bus)] += r.p_mw
S = gen.p_max_mw.sum(); Lsum = Lb.sum()
Dmax = 106.80738385818324

def build(D, out=None):
    n = pp.from_json('network.json')
    n.shunt.drop(n.shunt.index, inplace=True)
    ratio = (Lsum+D)/S
    ext_p=0
    for _,r in gen.iterrows():
        gid=r.gen_id
        if gid.startswith('sgen_'): n.sgen.at[int(gid.split('_')[1]),'p_mw']=r.p_max_mw*ratio
        elif gid.startswith('gen_'): n.gen.at[int(gid.split('_')[1]),'p_mw']=r.p_max_mw*ratio
        else: ext_p = r.p_max_mw*ratio
    n.load.loc[:, 'p_mw'] = [Lb[int(b)] for b in n.load.bus]
    idx2 = n.load.index[[int(b)==2 for b in n.load.bus]]
    n.load.at[idx2[0], 'p_mw'] += D
    pp.create_sgen(n, bus=int(n.ext_grid.bus.iloc[0]), p_mw=ext_p)
    if out is not None:
        if out.startswith('line_'): n.line.at[int(out.split('_')[1]),'in_service']=False
        else: n.trafo.at[int(out.split('_')[1]),'in_service']=False
    pp.rundcpp(n)
    return np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])

def allcons(D):
    out=[]
    f=build(D,None)
    for b,name in enumerate(br_ids):
        out.append((abs(f[b])/limits.loc[name,'normal_mw'], name, None, f[b], limits.loc[name,'normal_mw']))
    for ko in br_ids:
        f=build(D,ko)
        for b,name in enumerate(br_ids):
            if name==ko: continue
            out.append((abs(f[b])/limits.loc[name,'emergency_mw'], name, ko, f[b], limits.loc[name,'emergency_mw']))
    return out
for D in [Dmax-1e-6, Dmax, Dmax+1e-3, Dmax+1.0]:
    cs=allcons(D); cs.sort(reverse=True)
    print('D=',D,'max ratio',cs[0][0], 'top:', [(round(c[0],5),c[1],c[2]) for c in cs[:4]])
cs=allcons(Dmax); cs.sort(reverse=True)
print('n>=0.999 at Dmax:', [(c[1],c[2],c[0]) for c in cs if c[0]>=0.999])
print('gen ratio', (Lsum+Dmax)/S)
