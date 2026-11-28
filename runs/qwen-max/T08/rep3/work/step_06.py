import pandapower as pp, pandas as pd, numpy as np, json

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv'); prof = pd.read_csv('load_profile.csv')
h = prof['h'].values; T=len(h)
nb=len(net.bus)
base_load=np.zeros(nb)
for _,r in net.load.iterrows():
    if r.in_service: base_load[int(r.bus)] += r.p_mw*r.scaling
S=base_load.sum(); Gtot=gens.p_max_mw.sum(); Gb=np.zeros(nb)
for _,r in gens.iterrows(): Gb[int(r.bus)] += r.p_max_mw
net.sgen['p_mw']=0.0; net.gen['p_mw']=0.0; net.load=net.load.iloc[0:0]
for b in range(nb): pp.create_load(net,bus=b,p_mw=0.0)
L=lim.normal_mw.values

def check(pvec):
    worst=-1e9; ok=True
    for t in range(T):
        p=pvec[t]; total=h[t]*S+p
        inj=Gb/Gtot*total - h[t]*base_load; inj[22]-=p
        net.load['p_mw']=-inj
        pp.rundcpp(net)
        f=np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
        marg = L-np.abs(f); worst=max(worst, np.max(np.abs(f)-L))
        if np.max(np.abs(f)-L) > 1e-6: ok=False; print('violation hour',t+1, lim.branch_id[np.argmax(np.abs(f)-L)])
        assert abs(net.res_ext_grid.p_mw.values[0])<1e-8
    return ok, worst

sol=json.load(open('flex_solution.json'))
P=sol['P']; p=np.array(sol['p'])
ok,w = check(p); print('flex P=',P,'feasible:',ok,'max overload:',w)
rigid=77.77687499999979
ok2,w2 = check(np.full(T,rigid)); print('rigid P=',rigid,'feasible:',ok2,'max overload:',w2)
# also confirm rigid slightly above fails
ok3,w3 = check(np.full(T,rigid+0.01)); print('rigid+0.01 feasible:',ok3,'overload:',w3)

ans={"value": round(P,6), "rigid_value": round(rigid,6)}
json.dump(ans, open('answer.json','w'), indent=2)
print(ans)