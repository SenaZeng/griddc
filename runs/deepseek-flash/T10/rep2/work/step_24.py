import numpy as np, pandas as pd, pandapower as pp
H=np.load('H.npy'); gen=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
net0=pp.from_json('network.json'); nb=24
Lb=np.zeros(nb)
for _,r in net0.load.iterrows(): Lb[int(r.bus)]+=r.p_mw
Ltot=Lb.sum(); s=np.zeros(nb)
for _,r in gen.iterrows(): s[int(r.bus)]+=r.p_max_mw
S=s.sum(); w=s/S-np.eye(nb)[6]; u=Ltot*s/S-Lb
A=H@u; B=H@w; F=lim.normal_mw.values
b=np.load('bounds2.npz'); h=b['h']; T=len(h)
x=np.load('lp_res2.npy'); P=x[0]; d=x[1:T+1]; z=x[T+1:2*T+1]
r=d-z+np.concatenate([[0.0],z[:-1]]); xx=r-d
flow = A[:,None]*h[None,:] + B[:,None]*(P+xx)[None,:]
ratio=np.abs(flow)/F[:,None]
print('P=',P,'max flow ratio',ratio.max(), lim.branch_id[int(np.argmax(ratio.max(axis=1)))], 'hour',np.argmax(ratio.max(axis=0))+1)
print('dc nonneg', (P-d+r).min())
print('sumd',d.sum(),'lim',0.001*T*P)
# spot check with pandapower on tightest 5 hours
idx=np.argsort(ratio.max(axis=0))[::-1][:6]
L0=net0.load.p_mw.values
def flows(ht, dc):
    G = ht*Ltot + dc
    net=pp.from_json('network.json'); net.load['p_mw']=ht*L0
    net.gen.drop(net.gen.index,inplace=True); net.sgen.drop(net.sgen.index,inplace=True)
    for bb in range(nb):
        if w[bb]+ (1.0 if bb==6 else 0)>0: pass
    sv=s/S
    for bb in range(nb):
        if sv[bb]>0: pp.create_sgen(net,bb,p_mw=G*sv[bb],q_mvar=0.0)
    if dc!=0: pp.create_load(net,6,p_mw=dc,q_mvar=0.0)
    pp.rundcpp(net)
    return np.concatenate([net.res_line.p_from_mw.values,net.res_trafo.p_hv_mw.values])
for t in idx:
    dc=P-d[t]+r[t]
    f=flows(h[t],dc)
    print('hour',t+1,'pp ratio %.6f'%(np.abs(f)/F).max(), 'reduced %.6f'%ratio[:,t].max(), 'diff %.2e'%np.abs(f-flow[:,t]).max())
