import pandas as pd, numpy as np, pandapower as pp, json

net = pp.from_json('network.json')
g = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv')
hs = pd.read_csv('load_profile.csv')['h'].values
Gtot = g['p_max_mw'].sum()
base_load = net.load.p_mw.values.copy()
L0 = base_load.sum()

def set_dispatch(total):
    ratio = total/Gtot
    for _,r in g.iterrows():
        kind, idx = r.gen_id.rsplit('_',1); idx=int(idx)
        if kind=='gen': net.gen.at[idx,'p_mw']=r.p_max_mw*ratio
        elif kind=='sgen': net.sgen.at[idx,'p_mw']=r.p_max_mw*ratio

def flows():
    f=[]
    for _,r in lim.iterrows():
        kind, idx = r.branch_id.rsplit('_',1); idx=int(idx)
        if kind=='line': f.append(net.res_line.at[idx,'p_from_mw'])
        else: f.append(net.res_trafo.at[idx,'p_hv_mw'])
    return np.array(f)

set_dispatch(L0); pp.rundcpp(net); fA=flows()
net.load.p_mw=0.0
pp.create_load(net,bus=6,p_mw=1.0); dc_idx=net.load.index[-1]
set_dispatch(1.0); pp.rundcpp(net); fB=flows()

# verify superposition at several (h,P)
for h_test,P_test in [(0.73,40.0),(1.0,150.0),(0.48,0.0),(0.9,300.0)]:
    net.load.p_mw = np.append(base_load*h_test, P_test)
    set_dispatch(L0*h_test+P_test)
    pp.rundcpp(net)
    err=np.max(np.abs(flows()-(h_test*fA+P_test*fB)))
    print(h_test,P_test,'err',err)

# also check p_to equals -p_from (lossless) for lines and trafo ends
print('line balance', np.max(np.abs(net.res_line.p_from_mw+net.res_line.p_to_mw)))
print('trafo balance', np.max(np.abs(net.res_trafo.p_hv_mw+net.res_trafo.p_lv_mw)))

# solve max P: for each branch, each h: -lim <= h*fA + P*fB <= lim
lo, hi = 0.0, np.inf
bind=None
for i,r in lim.iterrows():
    L=r.normal_mw
    for h in hs:
        a=h*fA[i]; b=fB[i]
        if abs(b)<1e-12:
            if abs(a)>L+1e-9: print('infeasible at P=0', r.branch_id, h)
            continue
        # bounds
        p1=(L-a)/b; p2=(-L-a)/b
        plo,phi=min(p1,p2),max(p1,p2)
        if phi<hi: hi=phi; bind=(r.branch_id,h,'upper' if b>0 else 'lower')
        if plo>lo: lo=plo
print('P range:',lo,hi,'binding:',bind)
np.save('fA.npy',fA); np.save('fB.npy',fB)
json.dump({'value':round(float(hi),2)},open('answer.json','w'))
print(open('answer.json').read())