import pandapower as pp, pandas as pd, numpy as np
net=pp.from_json('network.json')
print(net.shunt[['bus','p_mw','q_mvar','in_service']])
base_load=net.load.p_mw.values.copy(); Lsum=base_load.sum(); GT=3405.0
gen=pd.read_csv('generators.csv'); cap=dict(zip(gen.gen_id,gen.p_max_mw))
def run(h,x,shunt_on=True,noshunt=False):
    net=pp.from_json('network.json')
    if not shunt_on: net.shunt['p_mw']=0.0; net.shunt['q_mvar']=0.0
    net.load['p_mw']=h*base_load
    ratio=(h*Lsum+x)/GT
    for i in net.gen.index: net.gen.at[i,'p_mw']=cap['gen_%d'%i]*ratio
    for i in net.sgen.index: net.sgen.at[i,'p_mw']=cap['sgen_%d'%i]*ratio
    pp.create_load(net,bus=6,p_mw=x,q_mvar=0.0)
    pp.rundcpp(net, trafo_model='t')
    return np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
f1=np.load('f1.npy'); f2=np.load('f2.npy')
fsh=run(0.5,20.0); fnsh=run(0.5,20.0,shunt_on=False)
print('shunt effect', np.abs(fsh-fnsh).max(), np.abs(fsh-(0.5*f1+20*f2)).max())
lim=pd.read_csv('limits.csv').normal_mw.values
x=np.load('res_x.npy'); T=8736; d=x[:T]; r=x[T:2*T]; P=x[-1]
hh=np.load('h_arr.npy')
for t in [1804,1827,1996,6004,3000,5000]:
    xv=P-d[t]+r[t]
    f=run(hh[t],xv)
    print(t, 'h',round(hh[t],4),'x',round(xv,3),'maxratio', np.round(np.abs(f/np.max(f*0+1)/lim).max() if False else (np.abs(f)/lim).max(),6), 'branch', np.argmax(np.abs(f)/lim), 'f', round(f[np.argmax(np.abs(f)/lim)],3), 'lim', lim[np.argmax(np.abs(f)/lim)])
xr=205.21309595410625
t=1804
f=run(hh[t],xr); print('rigid at min h: maxratio',(np.abs(f)/lim).max(), np.argmax(np.abs(f)/lim))