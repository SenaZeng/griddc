import numpy as np, pandas as pd, pandapower as pp, copy
net = pp.from_json('network.json')
gens=pd.read_csv('generators.csv'); limits=pd.read_csv('limits.csv')
x=np.load('x2.npy'); NG=len(gens); dc=x[NG]
norm=limits.normal_mw.values; emer=limits.emergency_mw.values
branches=[('line',i) for i in net.line.index]+[('trafo',i) for i in net.trafo.index]
def set_disp(netc):
    for j,r in gens.iterrows():
        if r.gen_id.startswith('gen_'): netc.gen.at[int(r.gen_id.split('_')[1]),'p_mw']=x[j]
        elif r.gen_id.startswith('sgen_'): netc.sgen.at[int(r.gen_id.split('_')[1]),'p_mw']=x[j]
    netc.load.at[1,'p_mw']=netc.load.at[1,'p_mw']+dc
    return netc
netc=set_disp(copy.deepcopy(net)); pp.rundcpp(netc)
f=np.concatenate([netc.res_line.p_from_mw.values, netc.res_trafo.p_hv_mw.values])
print('base ratios:')
for k in range(len(branches)):
    if abs(f[k])/norm[k]>0.97: print(branches[k], round(f[k],2), norm[k], round(abs(f[k])/norm[k],4))
print('ext_grid', netc.res_ext_grid.p_mw.values)
res=[]
for br in branches:
    netd=set_disp(copy.deepcopy(net)); kind,idx=br
    (netd.line if kind=='line' else netd.trafo).at[idx,'in_service']=False
    try:
        pp.rundcpp(netd)
    except Exception as e:
        print('skip',br); continue
    fd=np.concatenate([netd.res_line.p_from_mw.values, netd.res_trafo.p_hv_mw.values])
    m=np.ones(len(branches),bool); m[branches.index(br)]=False
    r=np.abs(fd)[m]/emer[m]
    res.append((r.max(),br,branches[int(np.where(m)[0][np.argmax(r)])],fd[m][np.argmax(r)],emer[m][np.argmax(r)]))
res.sort(reverse=True)
for t in res[:8]: print(t)
