import numpy as np, pandapower as pp, pandas as pd, json
s = np.load('sens.npz'); b = np.load('bounds.npz'); sol = np.load('lp_sol.npz')
c,A,B,h,lim = s['c'],s['A'],s['B'],s['h'],s['lim']
hi,lo = b['hi'],b['lo']; P = float(sol['P']); dd=sol['d']; rr=sol['r']
T=len(h); phi,rho,D,eps=0.3,0.15,6,0.001
p = P - dd + rr
print('p range', p.min(), p.max())
print('p within hourly bounds:', np.all(p>=lo-1e-7) and np.all(p<=hi+1e-7))
C=np.cumsum(dd); R=np.cumsum(rr)
print('R<=C:', np.all(R<=C+1e-7), 'R>=C(t-6):', np.all(R[D:]>=C[:-D]-1e-7))
print('terminal gap', R[-1]-C[-1], 'energy', C[-1], '<=', eps*P*T)
print('d cap ok', dd.max()<=phi*P+1e-9, 'r cap ok', rr.max()<=rho*P+1e-9)
Fl = c[None,:]+h[:,None]*A[None,:]+p[:,None]*B[None,:]
util = np.abs(Fl)/lim[None,:]
print('flex max utilization', util.max())
Flr = c[None,:]+h[:,None]*A[None,:]+205.21309595410625*B[None,:]
print('rigid max utilization', (np.abs(Flr)/lim[None,:]).max())

# cross-check with pandapower at the most stressed hour
gens = pd.read_csv('generators.csv'); Ptot=gens.p_max_mw.sum()
net0=pp.from_json('network.json'); base=net0.load.p_mw.values.copy(); L0=base.sum()
t = np.unravel_index(np.argmax(util), util.shape)[0]
for (hh,pp_dc,tag) in [(h[t],p[t],'flex'),(h[np.argmin(hi)],205.21309595410625,'rigid')]:
    net=pp.from_json('network.json')
    net.load.p_mw=base*hh; G=hh*L0+pp_dc
    for _,r in gens.iterrows():
        gid=r.gen_id
        if gid.startswith('sgen_'): net.sgen.at[int(gid[5:]),'p_mw']=r.p_max_mw*G/Ptot
        elif gid.startswith('gen_'): net.gen.at[int(gid[4:]),'p_mw']=r.p_max_mw*G/Ptot
    pp.create_load(net,bus=6,p_mw=pp_dc,q_mvar=0)
    pp.rundcpp(net)
    f=np.concatenate([net.res_line.p_from_mw.values,net.res_trafo.p_hv_mw.values])
    print(tag,'hour',t+1,'pp max util', (np.abs(f)/lim).max(), 'formula err', np.abs(f-(c+hh*A+pp_dc*B)).max())
print(json.load(open('answer.json')))