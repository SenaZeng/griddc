import pandapower as pp, numpy as np, pandas as pd, copy, json
net = pp.from_json('network.json')
print(net.shunt)
print("loads sum", net.load.p_mw.sum(), "n bus", len(net.bus))
# zero everything
net.load['p_mw']=0.0; net.load['q_mvar']=0.0
net.sgen['p_mw']=0.0; net.sgen['q_mvar']=0.0
net.gen['p_mw']=0.0
net.ext_grid['vm_pu']=1.0
net.shunt['p_mw']=0.0; net.shunt['q_mvar']=0.0
nb=len(net.bus); nbr=len(net.line)+len(net.trafo)
def get_flows(Pinj):
    n=copy.deepcopy(net)
    # add sgen injections: use one sgen per bus created
    df=pd.DataFrame({'bus':np.arange(nb),'p_mw':Pinj})
    n.sgen=pd.DataFrame({'name':None,'bus':np.arange(nb),'p_mw':Pinj,'q_mvar':0.0,'in_service':True,'type':None,'scaling':1.0,'controllable':False})
    pp.rundcpp(n)
    fl=np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])
    return fl
base=get_flows(np.zeros(nb))
print("base flows (should be 0):", np.abs(base).max())
M=np.zeros((nbr,nb))
for b in range(nb):
    e=np.zeros(nb); e[b]=1.0
    M[:,b]=get_flows(e)-base
np.save('M.npy',M)
print("max abs M col sums", M.sum(axis=0))
print(M[:, [0,6,12]])  # check slack col 12 ~ 0
np.set_printoptions(precision=4, suppress=True, linewidth=200)
print(M[:,6])
