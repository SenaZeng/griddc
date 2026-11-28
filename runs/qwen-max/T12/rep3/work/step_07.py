import numpy as np, pandas as pd, json, pandapower as pp
d=np.load('coef.npz'); A,B,G0=d['A'],d['B'],d['G0']
s=np.load('sol.npz'); phi,dv,rv,x=s['phi'],s['d'],s['r'],s['x']
lim=pd.read_csv('limits.csv'); prof=pd.read_csv('load_profile.csv'); task=json.load(open('task.json'))
P=task['P']; T=task['hours']; D=task['D']; rho=task['rho']; h=prof.h.values
scen=[None if t=='None' else (t.split("'")[1], int(t.split(',')[1].strip(' )'))) for t in d['scenarios']]
normal=lim.normal_mw.values; emerg=lim.emergency_mw.values

# full coefficient-based verification
worst=0; worst_info=None
for k,out in enumerate(scen):
    limits = normal if out is None else emerg
    mask=np.ones(len(lim),bool)
    if out is not None:
        mask[lim.branch_id.values==f'{out[0]}_{out[1]}']=False
    F = G0[k][:,None]+A[k][:,None]*h[None,:]+B[k][:,None]*x[None,:]
    ratio = np.abs(F[mask])/limits[mask,None]
    i,j = np.unravel_index(np.argmax(ratio), ratio.shape)
    if ratio[i,j]>worst: worst=ratio[i,j]; worst_info=(out, lim.branch_id.values[mask][i], j+1)
print('max usage ratio (must <=1):', worst, worst_info)

# flexibility checks
C=np.cumsum(dv); R=np.cumsum(rv)
print('d bounds ok:', (dv>=-1e-9).all(), (dv<=phi*P+1e-9).all())
print('r bounds ok:', (rv>=-1e-9).all(), (rv<=rho*P+1e-9).all())
lag=np.concatenate([np.zeros(D),C[:-D]])
print('C(t-6)<=R(t):', (lag<=R+1e-7).all(), 'R<=C:', (R<=C+1e-7).all(), 'R(T)=C(T):', abs(R[-1]-C[-1]))
print('x>=0:', x.min())

# direct rundcpp spot checks at binding hour and max-x hour
gens=pd.read_csv('generators.csv'); net0=pp.from_json('network.json')
base_load=net0.load.p_mw.values; Lbase=base_load.sum(); sumcap=gens.p_max_mw.sum()
branches=[(b.split('_')[0],int(b.split('_')[1])) for b in lim.branch_id]
def check(out,t):
    net=pp.from_json('network.json'); hh=h[t]; xx=x[t]; L=hh*Lbase+xx
    net.load.p_mw=base_load*hh; net.load.q_mvar=0
    pp.create_load(net,bus=7,p_mw=xx,q_mvar=0)
    for _,row in gens.iterrows():
        typ,idx=row.gen_id.rsplit('_',1); idx=int(idx)
        if typ=='gen': net.gen.loc[idx,'p_mw']=row.p_max_mw*L/sumcap
        elif typ=='sgen': net.sgen.loc[idx,'p_mw']=row.p_max_mw*L/sumcap
    if out:
        tp,i=out; (net.line if tp=='line' else net.trafo).loc[i,'in_service']=False
    pp.rundcpp(net)
    f=np.array([net.res_line.loc[i,'p_from_mw'] if tp=='line' else net.res_trafo.loc[i,'p_hv_mw'] for tp,i in branches])
    limits=normal if out is None else emerg
    mask=np.ones(len(lim),bool)
    if out: mask[lim.branch_id.values==f'{out[0]}_{out[1]}']=False
    print(out,'hour',t+1,'max ratio', (np.abs(f[mask])/limits[mask]).max(),
          'ext_grid p', net.res_ext_grid.p_mw.values[0], 'expected', 197*L/sumcap)
check(worst_info[0], worst_info[2]-1)
check(None, int(np.argmax(x)))
check(('line',10), int(np.argmax(x)))
print('phi =', phi, 'phi*P =', phi*P)