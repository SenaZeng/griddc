script = '''
# solve.py — T08 数据中心并网容量研究
# 二级安全等级 -> 只校核正常限额(4.1/4.4)；等比例发电计划(3.1)；直流潮流 rundcpp(2.1)
# 柔性协议: 可延迟30%, 补算功率15%, 时限4h, FIFO, 期初期末无积压
import numpy as np, pandas as pd, pandapower as pp, json
from scipy.optimize import linprog

net0 = pp.from_json('network.json')
g = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv'); prof = pd.read_csv('load_profile.csv')
base_load = net0.load.p_mw.copy(); total_cap = g.p_max_mw.sum(); base_total = base_load.sum()
gen_rows = g[g.gen_id.str.startswith('gen_')].reset_index(drop=True)
sgen_rows = g[g.gen_id.str.startswith('sgen_')].reset_index(drop=True)
eg = g[g.gen_id=='ext_grid_0'].iloc[0]
normal = lim.normal_mw.values; T = 24; NB = len(lim)

def flows(h, Pdc):
    net = pp.from_json('network.json')
    share = (base_total*h + Pdc)/total_cap   # 等比例: 出力/容量 相同, 总出力=总负荷(2.6)
    net.gen.p_mw = gen_rows.p_max_mw.values*share
    net.sgen.p_mw = sgen_rows.p_max_mw.values*share
    pp.create_sgen(net, bus=int(eg.bus), p_mw=eg.p_max_mw*share)  # ext_grid 机组按计划注入, 平衡节点兜底~0
    net.load.p_mw = base_load.values*h
    pp.create_load(net, bus=22, p_mw=Pdc)
    pp.rundcpp(net)
    return np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])

# 潮流对 Pdc 仿射: f_b(t) = A[t,b] + B[t,b]*Pdc
A = np.zeros((T,NB)); B = np.zeros((T,NB))
for t in range(T):
    h = prof.h.values[t]
    A[t] = flows(h, 0.0); B[t] = flows(h, 1.0) - A[t]
L = np.zeros(T); U = np.full(T, np.inf)
for t in range(T):
    U[t] = total_cap - base_total*prof.h.values[t]   # 机组容量约束
    for b in range(NB):
        a, bb, l = A[t,b], B[t,b], normal[b]
        if abs(bb) < 1e-12:
            assert abs(a) <= l + 1e-9
            continue
        p1, p2 = (-l-a)/bb, (l-a)/bb
        L[t] = max(L[t], min(p1,p2)); U[t] = min(U[t], max(p1,p2))
rigid = float(U.min())   # 恒定功率: 各小时上限取最小

# 柔性 LP: max P, 变量 [P, d_1..24, c_1..24]
alpha, beta, Ddl = 0.30, 0.15, 4
n = 1+2*T; cobj = np.zeros(n); cobj[0] = -1
Aub=[]; bub=[]; Aeq=[]; beq=[]
for t in range(T):
    r=np.zeros(n); r[0]=1; r[1+t]=-1; r[1+T+t]=1; Aub.append(r); bub.append(U[t])      # 用电<=U_t
    r=np.zeros(n); r[0]=-1; r[1+t]=1; r[1+T+t]=-1; Aub.append(r); bub.append(-L[t])    # 用电>=L_t(含>=0)
    r=np.zeros(n); r[0]=-alpha; r[1+t]=1; Aub.append(r); bub.append(0)                 # 推迟<=30%P
    r=np.zeros(n); r[0]=-beta; r[1+T+t]=1; Aub.append(r); bub.append(0)                # 补算<=15%P
    r=np.zeros(n); r[1+T:1+T+t+1]=1; r[1:1+t+1]=-1; Aub.append(r); bub.append(0)       # C_t<=D_t (不提前补)
    if t-Ddl>=0:
        r=np.zeros(n); r[1:1+t-Ddl+1]=1; r[1+T:1+T+t+1]=-1; Aub.append(r); bub.append(0) # C_t>=D_{t-4} (FFO时限)
r=np.zeros(n); r[1:1+T]=1; r[1+T:1+T+T]=-1; Aeq.append(r); beq.append(0)               # 期末无积压
res = linprog(cobj, A_ub=np.array(Aub), b_ub=np.array(bub), A_eq=np.array(Aeq), b_eq=np.array(beq),
              bounds=[(0,None)]*n, method='highs')
assert res.status==0
P = float(res.x[0]); d = res.x[1:1+T]; c = res.x[1+T:]; cons = P-d+c

# pandapower 逐小时完整校核
def worst(Pvec):
    w=0
    for t in range(T):
        w=max(w, float((np.abs(flows(prof.h.values[t], Pvec[t]))/normal).max()))
    return w
assert worst(cons) <= 1+1e-8 and worst(np.full(T,rigid)) <= 1+1e-8
json.dump({'value': round(P,6), 'rigid_value': round(rigid,6)}, open('answer.json','w'))
print('value=%.6f rigid_value=%.6f  worst_flex=%.10f worst_rigid=%.10f' % (P, rigid, worst(cons), worst(np.full(T,rigid))))
'''
open('solve.py','w').write(script)
import subprocess
r = subprocess.run(['python','solve.py'],capture_output=True,text=True,timeout=580)
print(r.stdout); print(r.stderr[-2000:] if r.stderr else '')
print(open('answer.json').read())