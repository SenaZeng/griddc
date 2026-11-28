import numpy as np, pandas as pd, pandapower as pp, copy
net = pp.from_json('network.json')
gens=pd.read_csv('generators.csv'); limits=pd.read_csv('limits.csv')
x=np.load('x.npy'); NG=len(gens); dc=x[NG]
norm=limits.normal_mw.values; emer=limits.emergency_mw.values
branches=[('line',i) for i in net.line.index]+[('trafo',i) for i in net.trafo.index]

def set_disp(netc):
    for j,r in gens.iterrows():
        if r.gen_id.startswith('gen_'): netc.gen.at[int(r.gen_id.split('_')[1]),'p_mw']=x[j]
        elif r.gen_id.startswith('sgen_'): netc.sgen.at[int(r.gen_id.split('_')[1]),'p_mw']=x[j]
    netc.load.at[1,'p_mw']=netc.load.at[1,'p_mw']+dc
    # ext_grid dispatch is implicit; check balance
    return netc

def getflows(netc):
    pp.rundcpp(netc)
    return np.concatenate([netc.res_line.p_from_mw.values, netc.res_trafo.p_hv_mw.values]), netc.res_ext_grid.p_mw.values

netc=set_disp(copy.deepcopy(net))
f,eg=getflows(netc)
print('base max ratio', np.max(np.abs(f)/norm), 'viol', (np.abs(f)>norm+1e-6).sum())
print('ext grid p', eg, 'expected', x[gens.index[gens.gen_id=='ext_grid_0'][0]])
worst=0; worstinfo=None
for br in branches:
    netd=set_disp(copy.deepcopy(net))
    kind,idx=br
    (netd.line if kind=='line' else netd.trafo).at[idx,'in_service']=False
    try:
        fd,eg2=getflows(netd)
    except Exception as e:
        print('fail',br,e); continue
    m=np.ones(len(branches),bool); m[branches.index(br)]=False
    r=np.abs(fd)[m]/emer[m]
    if r.max()>worst: worst=r.max(); worstinfo=(br, fd[m][np.argmax(r)], emer[m][np.argmax(r)])
print('worst contingency ratio', worst, worstinfo)
