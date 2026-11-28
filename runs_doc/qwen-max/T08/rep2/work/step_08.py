import numpy as np, pandas as pd, pandapower as pp, json
A=np.load('A.npy'); B=np.load('B.npy'); L=np.load('L.npy'); U=np.load('U.npy')
lim=pd.read_csv('limits.csv'); normal=lim.normal_mw.values
T=24
# identify binding branches at hours 17,18,19 (index 16,17,18)
for t in [16,17,18]:
    ratio=(np.abs(A[t]+B[t]*U[t]))/normal
    b=int(np.argmax(ratio))
    print('hour',t+1,'binding',lim.branch_id[b],'U=',U[t])
# exact flex P assuming binding: 0.6P = 3P-(U17+U18+U19) -> P=(U17+U18+U19)/2.4
Pexact=(U[16]+U[17]+U[18])/2.4
print('P exact formula:',Pexact)
lp=json.load(open('lp_result.json'))
print('LP P:',lp['P'])

# full verification with pandapower
g=pd.read_csv('generators.csv'); prof=pd.read_csv('load_profile.csv')
net0=pp.from_json('network.json'); base_load=net0.load.p_mw.copy()
total_cap=g.p_max_mw.sum(); base_total=base_load.sum()
gen_rows=g[g.gen_id.str.startswith('gen_')].reset_index(drop=True)
sgen_rows=g[g.gen_id.str.startswith('sgen_')].reset_index(drop=True)
eg=g[g.gen_id=='ext_grid_0'].iloc[0]

def check(Pdc_vec):
    worst=0; worstinfo=None
    for t in range(T):
        net=pp.from_json('network.json')
        h=prof.h.values[t]; P=Pdc_vec[t]
        share=(base_total*h+P)/total_cap
        assert share<=1+1e-12
        net.gen.p_mw=gen_rows.p_max_mw.values*share
        net.sgen.p_mw=sgen_rows.p_max_mw.values*share
        pp.create_sgen(net,bus=int(eg.bus),p_mw=eg.p_max_mw*share)
        net.load.p_mw=base_load.values*h
        pp.create_load(net,bus=22,p_mw=P)
        pp.rundcpp(net)
        f=np.concatenate([net.res_line.p_from_mw.values,net.res_trafo.p_hv_mw.values])
        r=np.abs(f)/normal
        if r.max()>worst: worst=r.max(); worstinfo=(t+1,lim.branch_id[int(np.argmax(r))])
    return worst,worstinfo

P=lp['P']; d=np.array(lp['d']); c=np.array(lp['c']); cons=P-d+c
w,info=check(cons); print('flex worst loading ratio:',w,info)
rigid=U.min()
w2,info2=check(np.full(T,rigid)); print('rigid worst:',w2,info2)
# also check slightly above flex fails
w3,info3=check(np.where(np.arange(T)==17, P+0.01-0.3*(P+0.01), cons)); print('sanity +0.01 at hr18 max defer:',w3,info3)
json.dump({'value':round(Pexact,6),'rigid_value':round(float(rigid),6)},open('answer.json','w'))
print(open('answer.json').read())