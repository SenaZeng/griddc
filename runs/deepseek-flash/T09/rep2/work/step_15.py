import numpy as np, pandas as pd, pandapower as pp, pandapower.create as pc
A=np.load('A.npy')
net=pp.from_json('network.json'); lim=pd.read_csv('limits.csv'); gen=pd.read_csv('generators.csv'); lp=pd.read_csv('load_profile.csv')
nb=len(net.bus); T=len(lp); h=lp.h.values
D1=net.load.p_mw.sum()
load0=np.zeros(nb)
for b,v in zip(net.load.bus,net.load.p_mw): load0[b]+=v
S=np.zeros(nb)
for b,v in zip(gen.bus,gen.p_max_mw): S[b]+=v
alpha=S/S.sum()
A1=A@(alpha*D1-load0); B1=A@(alpha-(np.arange(nb)==0))
L=lim.normal_mw.values

def sim(hour, u):
    n2=net.deepcopy()
    n2.load['p_mw']=h[hour]*load0[n2.load.bus.values]
    n2.gen['in_service']=False; n2.sgen['in_service']=False
    total=h[hour]*D1+u
    g=alpha*total
    for b in range(nb):
        p=g[b]-(u if b==0 else 0.0)
        pc.create_sgen(n2,b,p_mw=p)
    pp.rundcpp(n2,check_connectivity=False)
    return np.concatenate([n2.res_line.p_from_mw.values, n2.res_trafo.p_hv_mw.values])

# rigid
Prig=372.2955762363829
f=sim(148, Prig)  # hour 149
print('rigid: line_0 flow', f[0], 'limit', L[0], 'max ratio', np.abs(f/L).max(), lim.branch_id[int(np.argmax(np.abs(f/L)))])
f=sim(148, Prig-1e-6); print('slightly below', f[0])
# check model vs sim for a random hour/u
for hour,u in [(0,100.0),(75,500.0),(148,374.0)]:
    fs=sim(hour,u); fm=h[hour]*A1+u*B1
    print('model err', np.abs(fs-fm).max())
