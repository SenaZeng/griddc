import pandapower as pp, numpy as np, pickle
def base_net():
    net = pp.from_json('network.json')
    net.load['p_mw']=0.0; net.gen['p_mw']=0.0; net.sgen['p_mw']=0.0
    return net
A=[]
for i in range(24):
    net = base_net()
    row = net.sgen.iloc[0].copy(); row['bus']=i; row['p_mw']=1.0
    net.sgen.loc[len(net.sgen)] = row
    pp.rundcpp(net)
    f = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
    assert not np.isnan(f).any(), i
    A.append(f)
A=np.array(A).T
print(A.shape)
pickle.dump(A, open('A.pkl','wb'))
# sanity: sum-zero check - flows for injection pattern 1 at bus0, -1 at bus1 
print(A[:,0][:5])
