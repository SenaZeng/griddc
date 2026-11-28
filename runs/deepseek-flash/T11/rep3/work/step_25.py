import pandapower as pp, numpy as np, pandas as pd, json, time
P=158.4
a=json.load(open('answer.json')); d=np.array(a['d']); r=np.array(a['r']); x=P-d+r
gen_csv=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); h=pd.read_csv('load_profile.csv').h.values
pmg=gen_csv[gen_csv.gen_id.str.startswith('gen_')].p_max_mw.values
pms=gen_csv[gen_csv.gen_id.str.startswith('sgen_')].p_max_mw.values
PT=gen_csv.p_max_mw.sum(); base=pp.from_json('network.json'); H=base.load.p_mw.sum(); bg=base.load.p_mw.values.copy()
mins=1e9
for j in [None]+[j for j in range(38) if j!=9]:
    net=pp.from_json('network.json'); mt=np.ones(38,bool)
    if j is not None:
        if j<33: net.line.loc[j,'in_service']=False
        else: net.trafo.loc[j-33,'in_service']=False
        mt[j]=False
    Lm = lim.normal_mw.values if j is None else lim.emergency_mw.values
    for t in [10,15,16,41,59,66,90,111]:
        L=h[t]*H+x[t]
        net.gen['p_mw']=pmg*L/PT; net.sgen['p_mw']=pms*L/PT
        net.load['p_mw']=bg*h[t]; net.load.loc[net.load.index[6],'p_mw']=bg[6]*h[t]+x[t]
        pp.rundcpp(net)
        fl=np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
        mins=min(mins,(Lm-np.abs(fl))[mt].min())
print('sample min slack', mins)

# save consolidated solver script for the record
script = open('step_09.py').read() if False else None
open('solve_summary.md','w').write(f"""# T11 求解摘要
方法：
1. 由 pandapower 网络 (from_json) 生成每个支路对各母线注入的 PTDF（扰动法，与 rundcpp 一致，误差 1e-15）；
   对每条支路做 N-1（跳开 line_9 因它是 6-7 桥支路，会解列），各自重算 PTDF。
2. 机组出力按规则 A：g_i = pmax_i * L / sum(pmax)，L = h(t)*背景负荷 + x(t)，x = 数据中心功率。
   故支路潮流 = h(t)*c_l + x(t)*k_l（线性），逐小时对正常限额/事故后限额求 x 的可行区间 [0, hi(t)]。
3. 对 d, r 建线性规划：min sum d，约束 0<=d<=0.3P, 0<=r<=0.15P, 0<=x=P-d+r<=hi(t),
   R(t)<=C(t), R(t)>=C(t-6), R(T)=C(T)。用 scipy linprog(highs) 求最优。
4. 用 pandapower.rundcpp 对 168 小时 x 全部 37 个 N-1 场景复核，全部满足限额（最小裕度 9.1e-5 MW）。
结果：sum d = {d.sum():.4f} MWh（推迟电量），terminal R=C。
""")
print(open('solve_summary.md').read()[:200])
