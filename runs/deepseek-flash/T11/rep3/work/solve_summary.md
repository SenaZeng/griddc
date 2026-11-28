# T11 求解摘要
方法：
1. 由 pandapower 网络 (from_json) 生成每个支路对各母线注入的 PTDF（扰动法，与 rundcpp 一致，误差 1e-15）；
   对每条支路做 N-1（跳开 line_9 因它是 6-7 桥支路，会解列），各自重算 PTDF。
2. 机组出力按规则 A：g_i = pmax_i * L / sum(pmax)，L = h(t)*背景负荷 + x(t)，x = 数据中心功率。
   故支路潮流 = h(t)*c_l + x(t)*k_l（线性），逐小时对正常限额/事故后限额求 x 的可行区间 [0, hi(t)]。
3. 对 d, r 建线性规划：min sum d，约束 0<=d<=0.3P, 0<=r<=0.15P, 0<=x=P-d+r<=hi(t),
   R(t)<=C(t), R(t)>=C(t-6), R(T)=C(T)。用 scipy linprog(highs) 求最优。
4. 用 pandapower.rundcpp 对 168 小时 x 全部 37 个 N-1 场景复核，全部满足限额（最小裕度 9.1e-5 MW）。
结果：sum d = 235.5120 MWh（推迟电量），terminal R=C。
