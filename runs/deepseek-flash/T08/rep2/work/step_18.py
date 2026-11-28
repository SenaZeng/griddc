import numpy as np, pandas as pd, pickle, pandapower as pp
from scipy.optimize import linprog
M=pickle.load(open('model.pkl','rb')); sol=pickle.load(open('sol.pkl','rb'))
A=M['A']; limits=M['limits']; pmax_bus=M['pmax_bus']; loads=M['loads']; Ltot0=M['Ltot0']; Gtot=M['Gtot']
prof=pd.read_csv('load_profile.csv'); hs=prof.h.values
net0=pp.from_json('network.json')
P=sol['P']; d=sol['d']; r=sol['r']
def direct(h,Pc):
    net=pp.from_json('network.json')
    net.load['p_mw']=h*net0.load.p_mw.values
    factor=(h*Ltot0+Pc)/Gtot
    net.gen['p_mw']=[gm*factor for gm in net0.gen.max_p_mw.values]
    net.sgen['p_mw']=[gm*factor for gm in net0.sgen.max_p_mw.values]
    row=net.load.iloc[0].copy(); row['bus']=22; row['p_mw']=Pc; net.load.loc[len(net.load)]=row
    pp.rundcpp(net)
    return np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
for t in range(24):
    f=direct(hs[t],P-d[t]+r[t])
    v=np.abs(f)-limits
    if v.max()> -1e-6: print(t+1, hs[t], P-d[t]+r[t], v.max())
print('min slack', min((limits-np.abs(direct(hs[t],P-d[t]+r[t]))).min() for t in range(24)))
# rigid verify
print('rigid', M['c'][np.argmax(np.abs(M['c']))])
for t in [17,18,19,20]:
    f=direct(hs[t],P)
    print('rigid hour',t+1,'max ratio', np.max(np.abs(f)/limits))
