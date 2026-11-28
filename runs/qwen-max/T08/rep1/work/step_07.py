import pandapower as pp, pandas as pd, numpy as np, json

net0 = pp.from_json('network.json')
limits = pd.read_csv('limits.csv')
# check branch mapping
for _,row in limits.iterrows():
    kind, idx = row.branch_id.split('_'); idx=int(idx)
    if kind=='line':
        assert net0.line.at[idx,'from_bus']==row.from_bus and net0.line.at[idx,'to_bus']==row.to_bus
        assert net0.line.at[idx,'in_service']
    else:
        assert net0.trafo.at[idx,'hv_bus']==row.from_bus and net0.trafo.at[idx,'lv_bus']==row.to_bus
        assert net0.trafo.at[idx,'in_service']
assert len(net0.line)==33 and len(net0.trafo)==5
print('branch mapping OK')

gens = pd.read_csv('generators.csv'); prof = pd.read_csv('load_profile.csv')
L = net0.load.p_mw.sum(); pmax_total = gens.p_max_mw.sum()
ans = json.load(open('answer.json')); P = ans['value']

# reconstruct schedule analytically
ub17, ub18 = 91.87615364583302, 77.77687499999975
fA=np.load('fA.npy'); fB=np.load('fB.npy'); lim=limits.normal_mw.values
h=prof.h.values
# recompute ub exactly
ub=[]
for t in range(24):
    a=h[t]*fA; hi=np.inf
    for j in range(len(lim)):
        if abs(fB[j])>1e-12:
            hi=min(hi,max((lim[j]-a[j])/fB[j],(-lim[j]-a[j])/fB[j]))
    ub.append(hi)
ub=np.array(ub)
x = np.minimum(P, ub)  # defer only when needed
d = P - x; r = np.zeros(24)
# recover greedily within rules
C=np.cumsum(d); Rprev=0
for t in range(24):
    head = min(0.15*P, ub[t]-P) if ub[t]>P else 0.0
    need_by_deadline = C[t-4] if t>=4 else 0.0
    rr = max(0.0, need_by_deadline - Rprev)
    rr = min(rr, head, C[t]-Rprev)
    # also try to recover extra if remaining deadline pressure
    r[t]=rr; Rprev+=rr
# top-up recovery to clear backlog by t=23 using spare capacity
for t in range(24):
    if Rprev < C[-1]:
        head = min(0.15*P - r[t], max(0.0, ub[t]-(P-d[t]+r[t])))
        add = min(head, C[-1]-Rprev, C[t]-Rprev)
        r[t]+=add; Rprev+=add
x = P - d + r
print('backlog cleared:', np.isclose(r.sum(), d.sum()), 'R(T)=',r.sum(),'C(T)=',d.sum())
# check cumulative rules
for t in range(24):
    assert np.cumsum(r)[t] <= np.cumsum(d)[t]+1e-9
    if t>=4: assert np.cumsum(d)[t-4] <= np.cumsum(r)[t]+1e-9
assert np.all(d<=0.3*P+1e-9) and np.all(r<=0.15*P+1e-9)

# direct pandapower verification each hour
worst=0
for t in range(24):
    n = pp.from_json('network.json')
    n.load.p_mw *= h[t]; n.load.scaling=1.0
    n.gen.p_mw=0.0; n.sgen.p_mw=0.0; n.gen.vm_pu=1.0; n.ext_grid.vm_pu=1.0
    total = h[t]*L + x[t]
    for _,g in gens.iterrows():
        pid,bus,pm=g.gen_id,g.bus,g.p_max_mw; p=pm/pmax_total*total
        if pid.startswith('gen_'): n.gen.at[int(pid[4:]),'p_mw']=p
        elif pid.startswith('sgen_'): n.sgen.at[int(pid[5:]),'p_mw']=p
        else: pp.create_gen(n,bus=bus,p_mw=p,vm_pu=1.0)
    pp.create_load(n,bus=22,p_mw=x[t],q_mvar=0.0)
    pp.rundcpp(n)
    f=np.concatenate([n.res_line.p_from_mw.values,n.res_trafo.p_hv_mw.values])
    worst=max(worst,np.max(np.abs(f)/lim))
print('direct check worst |flow|/limit =', worst)
assert worst <= 1+1e-9
print('final answer:', ans)