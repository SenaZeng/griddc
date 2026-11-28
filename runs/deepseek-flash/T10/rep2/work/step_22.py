import numpy as np, pandas as pd, pandapower as pp
H=np.load('H.npy')
gen=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
net0=pp.from_json('network.json')
nb=24
Lb=np.zeros(nb)
for _,r in net0.load.iterrows(): Lb[int(r.bus)]+=r.p_mw
Ltot=Lb.sum(); s=np.zeros(nb)
for _,r in gen.iterrows(): s[int(r.bus)]+=r.p_max_mw
S=s.sum(); v=s/S
F=lim.normal_mw.values
def build(Lvec):
    net=pp.from_json('network.json')
    net.load['p_mw']=Lvec.copy()
    net.gen.drop(net.gen.index,inplace=True)
    net.sgen.drop(net.sgen.index,inplace=True)
    for b in range(nb):
        if v[b]>0: pp.create_sgen(net,b,p_mw=v[b],q_mvar=0.0)
    return net
# rigid check at min-h hour
b=np.load('bounds2.npz'); Gup=b['Gup']; h=b['h']; T=len(Gup)
tmin=int(np.argmin(Gup))
print('min Gup hour',tmin+1,'h',h[tmin],'P',Gup[tmin])
for P in [Gup[tmin], Gup[tmin]+0.5]:
    Lvec=h[tmin]*Lb; Lvec[6]+=P
    G=h[tmin]*Ltot+P
    net=pp.from_json('network.json'); net.load['p_mw']=Lvec.copy()
    net.gen.drop(net.gen.index,inplace=True); net.sgen.drop(net.sgen.index,inplace=True)
    for bb in range(nb):
        if v[bb]>0: pp.create_sgen(net,bb,p_mw=G*v[bb],q_mvar=0.0)
    pp.rundcpp(net)
    f=np.concatenate([net.res_line.p_from_mw.values,net.res_trafo.p_hv_mw.values])
    ratio=np.abs(f)/F
    print('P=%.4f max ratio %.6f'%(P,ratio.max()), lim.branch_id[int(np.argmax(ratio))])
