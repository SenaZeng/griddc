import pandapower as pp, numpy as np, pandas as pd, time
P=158.4; T=168
gen_csv = pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv')
lp = pd.read_csv('load_profile.csv'); h=lp.h.values
sol=np.load('lp_sol.npz'); dv=np.round(sol['d'],6); rv=np.round(sol['r'],6)
x = P - dv + rv
pmax_gen = gen_csv[gen_csv.gen_id.str.startswith('gen_')].p_max_mw.values
pmax_sgen = gen_csv[gen_csv.gen_id.str.startswith('sgen_')].p_max_mw.values
PT = gen_csv.p_max_mw.sum()
base = pp.from_json('network.json'); H=base.load.p_mw.sum(); bg=base.load.p_mw.values.copy()

t0=time.time(); viol=[]; worst=[]
for j in range(38):
    if j==9: continue
    net = pp.from_json('network.json')
    if j<33: net.line.loc[j,'in_service']=False
    else: net.trafo.loc[j-33,'in_service']=False
    mt = np.ones(38,bool); mt[j]=False
    em = lim.emergency_mw.values
    wst=(-1e9,None)
    for t in range(T):
        L = h[t]*H + x[t]
        net.gen['p_mw']=pmax_gen*L/PT; net.sgen['p_mw']=pmax_sgen*L/PT
        net.load['p_mw']=bg*h[t]; net.load.loc[net.load.index[6],'p_mw']=bg[6]*h[t]+x[t]
        pp.rundcpp(net)
        fl = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
        v = np.abs(fl)[mt] - em[mt]
        if v.max()>1e-6: viol.append((j,t,int(np.where(mt)[0][v.argmax()]),float(v.max())))
        if v.max()>wst[0]: wst=(v.max(),t)
    print(j, 'max slack', round(-wst[0],4), 'at hour', wst[1], flush=True)
print('total time', time.time()-t0)
print('violations', len(viol), viol[:5])
