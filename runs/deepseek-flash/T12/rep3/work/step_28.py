import subprocess
code = r'''
import pandapower as pp, numpy as np, pandas as pd, pickle, networkx as nx
P=157.3; Ltot=2946.045; Gmax=3405.0
gen=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv')
h=pd.read_csv('load_profile.csv').h.values
sol=pickle.load(open('solution.pkl','rb')); DC=sol['DC']
def make_net(t,out=None):
    net=pp.from_json('network.json'); net._ppc=None
    net.load['scaling']=h[t]
    i=len(net.load); net.load.loc[i]=net.load.iloc[0]
    net.load.at[i,'bus']=7; net.load.at[i,'p_mw']=DC[t]; net.load.at[i,'q_mvar']=0.0; net.load.at[i,'scaling']=1.0
    S=h[t]*Ltot+DC[t]
    for _,r in gen.iterrows():
        kind=r.gen_id.split('_')[0]; idx=int(r.gen_id.split('_')[-1]); p=r.p_max_mw*S/Gmax
        if kind=='gen': net.gen.at[idx,'p_mw']=p
        elif kind=='sgen': net.sgen.at[idx,'p_mw']=p
    if out is not None:
        if out<33: net.line.at[out,'in_service']=False
        else: net.trafo.at[out-33,'in_service']=False
    pp.rundcpp(net)
    return net
worst=[]
for t in [0,8,19,39,59,79,119,167]:
    net=make_net(t)
    res=np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
    r0=np.max(np.abs(res)/lim['normal_mw'].values)
    worst.append(('base',t+1,r0))
    for k in range(38):
        if k==9: continue
        n2=make_net(t,out=k)
        res=np.concatenate([n2.res_line.p_from_mw.values, n2.res_trafo.p_hv_mw.values])
        rr=np.abs(res)/lim['emergency_mw'].values
        rr[k]=0
        worst.append((lim.branch_id[k],t+1,rr.max()))
w=sorted(worst,key=lambda z:-z[2])[:8]
print('worst ratios'); [print(x) for x in w]
print('max ratio',w[0][2],'<=1:',w[0][2]<=1.0)
'''
open('verify2.py','w').write(code)
r=subprocess.run(['python','verify2.py'],capture_output=True,text=True); print(r.stdout, r.stderr[-2000:])
