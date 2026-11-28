import pandapower as pp, numpy as np, pandas as pd, json
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv'); prof = pd.read_csv('load_profile.csv')
h = prof['h'].values
nbus=len(net.bus)
Gtot=gens.p_max_mw.sum()
pmax_bus=np.zeros(nbus)
for b,p in zip(gens.bus,gens.p_max_mw): pmax_bus[b]+=p
L_bus=np.zeros(nbus)
for b,p in zip(net.load.bus,net.load.p_mw*net.load.scaling): L_bus[b]+=p
Ltot=L_bus.sum()
P=json.load(open('result_tmp.json'))['Pmax']

m = pp.from_json('network.json')
m.load=m.load.iloc[0:0]; m.gen=m.gen.iloc[0:0]; m.sgen=m.sgen.iloc[0:0]
m.ext_grid['p_mw']=0.0
for b in range(nbus): pp.create_load(m,bus=b,p_mw=0.0,q_mvar=0.0)
limits=lim.normal_mw.values
maxratio=0; worst=None
for t in range(len(h)):
    total = h[t]*Ltot + P
    inj = pmax_bus*total/Gtot - h[t]*L_bus
    inj[6]-=P
    assert (pmax_bus*total/Gtot <= pmax_bus+1e-9).all()
    m.load['p_mw']=-inj
    pp.rundcpp(m)
    f=np.concatenate([m.res_line.p_from_mw.values,m.res_trafo.p_hv_mw.values])
    r=np.abs(f)/limits
    if r.max()>maxratio: maxratio=r.max(); worst=(t+1,lim.branch_id[r.argmax()],f[r.argmax()],limits[r.argmax()])
print('P =',P,'max |flow|/limit over 168h =',maxratio,'worst:',worst)
# also confirm slightly larger P violates
P2=P+0.01
t=148
total=h[t]*Ltot+P2
inj=pmax_bus*total/Gtot - h[t]*L_bus; inj[6]-=P2
m.load['p_mw']=-inj
pp.rundcpp(m)
f=np.concatenate([m.res_line.p_from_mw.values,m.res_trafo.p_hv_mw.values])
print('at P+0.01, hour149 line_9 flow:',f[9],'limit',limits[9])
json.dump({"value": round(float(P),2)}, open('answer.json','w'))
print(open('answer.json').read())
