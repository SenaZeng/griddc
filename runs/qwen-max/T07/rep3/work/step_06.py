code = '''
# T07 solver: max constant data-center power at bus 6 under Rule A, DC flow, normal limits.
# Injection at hour t: p(t,P) = h(t)*v1 + P*v2 with
#   v1 = (pmax_bus/Gtot)*Ltot - L_bus,  v2 = pmax_bus/Gtot - e6.
# DC flows are linear: f_b(t,P) = h(t)*A_b + P*B_b  (A,B from pandapower.rundcpp).
# Intersect |f_b| <= limit_b over all branches and 168 hours -> P interval; take upper end.
import pandapower as pp, numpy as np, pandas as pd, json
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv')
h = pd.read_csv('load_profile.csv')['h'].values
nbus = len(net.bus)
Gtot = gens.p_max_mw.sum()
pmax_bus = np.zeros(nbus)
for b,p in zip(gens.bus, gens.p_max_mw): pmax_bus[b]+=p
L_bus = np.zeros(nbus)
for b,p in zip(net.load.bus, net.load.p_mw*net.load.scaling): L_bus[b]+=p
Ltot = L_bus.sum()
v1 = pmax_bus/Gtot*Ltot - L_bus
v2 = pmax_bus/Gtot; v2[6] -= 1.0
m = pp.from_json('network.json')
m.load=m.load.iloc[0:0]; m.gen=m.gen.iloc[0:0]; m.sgen=m.sgen.iloc[0:0]
m.ext_grid['p_mw']=0.0
for b in range(nbus): pp.create_load(m,bus=b,p_mw=0.0,q_mvar=0.0)
def flows(v):
    m.load['p_mw']=-v; pp.rundcpp(m)
    return np.concatenate([m.res_line.p_from_mw.values, m.res_trafo.p_hv_mw.values])
A, B = flows(v1), flows(v2)
limits = lim.normal_mw.values
up, lo = np.inf, 0.0
for bi in range(len(limits)):
    for t in range(len(h)):
        a, b, L = h[t]*A[bi], B[bi], limits[bi]
        if abs(b) < 1e-12:
            assert abs(a) <= L + 1e-9
            continue
        p1, p2 = (L-a)/b, (-L-a)/b
        up = min(up, max(p1,p2)); lo = max(lo, min(p1,p2))
Pmax = min(up, Gtot - h.max()*Ltot)   # also respect unit maxima under Rule A
assert lo <= Pmax
json.dump({"value": round(float(Pmax),2)}, open('answer.json','w'))
print(Pmax)
'''
open('solve.py','w').write(code)
import subprocess
print(subprocess.run(['python','solve.py'],capture_output=True,text=True).stdout)
print(open('answer.json').read())
