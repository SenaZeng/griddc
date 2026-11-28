import numpy as np, pandas as pd, pandapower as pp
gen=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
net0=pp.from_json('network.json')
nb=24
L0=net0.load.p_mw.values.copy()
Ltot=L0.sum(); s=np.zeros(nb)
for _,r in gen.iterrows(): s[int(r.bus)]+=r.p_max_mw
S=s.sum(); v=s/S
F=lim.normal_mw.values
b=np.load('bounds2.npz'); Gup=b['Gup']; h=b['h']; T=len(Gup)
def flows(ht, dc):
    G = ht*Ltot + dc
    net=pp.from_json('network.json')
    net.load['p_mw']=ht*L0
    net.gen.drop(net.gen.index,inplace=True); net.sgen.drop(net.sgen.index,inplace=True)
    for bb in range(nb):
        if v[bb]>0: pp.create_sgen(net,bb,p_mw=G*v[bb],q_mvar=0.0)
    if dc!=0: pp.create_load(net,6,p_mw=dc,q_mvar=0.0)
    pp.rundcpp(net)
    return np.concatenate([net.res_line.p_from_mw.values,net.res_trafo.p_hv_mw.values])
tmin=int(np.argmin(Gup))
for P in [Gup[tmin], Gup[tmin]+0.5]:
    f=flows(h[tmin],P); ratio=np.abs(f)/F
    print('P=%.4f max ratio %.6f'%(P,ratio.max()), lim.branch_id[int(np.argmax(ratio))], 'ext_grid', )
