import pandapower as pp, pandas as pd, numpy as np
h=np.load('h_arr.npy'); hi=np.load('hi.npy'); f1=np.load('f1.npy'); f2=np.load('f2.npy')
lim=pd.read_csv('limits.csv').normal_mw.values
Pr=hi.min(); i0=int(np.argmin(hi))
print('rigid',Pr,'hour idx',i0,'h',h[i0])
f=h[i0]*f1+Pr*f2
print('maxratio rigid',(np.abs(f)/lim).max(),'branch',np.argmax(np.abs(f)/lim))
# pandapower verification
net=pp.from_json('network.json'); base=net.load.p_mw.values.copy(); Lsum=base.sum(); GT=3405.0
gen=pd.read_csv('generators.csv'); cap=dict(zip(gen.gen_id,gen.p_max_mw))
def run(hh,x):
    net=pp.from_json('network.json')
    net.load['p_mw']=hh*base
    ratio=(hh*Lsum+x)/GT
    for i in net.gen.index: net.gen.at[i,'p_mw']=cap['gen_%d'%i]*ratio
    for i in net.sgen.index: net.sgen.at[i,'p_mw']=cap['sgen_%d'%i]*ratio
    pp.create_load(net,bus=6,p_mw=x,q_mvar=0.0)
    pp.rundcpp(net, trafo_model='t')
    return np.concatenate([net.res_line.p_from_mw.values,net.res_trafo.p_hv_mw.values])
fr=run(h[i0],Pr)
print('pp rigid ratio',(np.abs(fr)/lim).max(), np.argmax(np.abs(fr)/lim), fr[np.argmax(np.abs(fr)/lim)], lim[np.argmax(np.abs(fr)/lim)])
print('g上限 check: h*Lsum+P', h[i0]*Lsum+Pr, 'GT', GT)
print('all gen within max? ratio',(h[i0]*Lsum+Pr)/GT)
np.save('Pr.npy',np.array([Pr]))