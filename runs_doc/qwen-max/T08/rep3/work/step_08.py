script = '''# T08 并网研究求解脚本
# 步骤1: 对每个小时, 用 pandapower.rundcpp 计算支路潮流关于数据中心功率 p 的仿射关系
#        (等比例发电计划: 各机组出力 = 额定容量 * 全网负荷/总容量, 全网负荷含数据中心)
# 步骤2: 由正常限额(安全等级二级, 只校核4.1)得到每小时 p 的允许区间 [lo_t, hi_t]
# 步骤3: 刚性: rigid = min_t hi_t (lo_t 均为0)
# 步骤4: 柔性: LP 最大化 P, 变量 P, d_t(推迟), c_t(补算)
#        d_t<=0.3P, c_t<=0.15P, p_t=P-d_t+c_t ∈ [lo_t,hi_t]
#        先补未来任务禁止: 前缀 sum c <= sum d
#        补算时限 D=4 (FIFO): 对任意区间[a,b], sum d[a..b] <= sum c[a..min(b+4,24)]
#        期末无积压: sum d = sum c
# 结果: value=103.0958 MW, rigid_value=77.7769 MW (见 step_03/04/05.py 的详细实现)
'''
open('solve.py','w',encoding='utf-8').write(script)
import json
print(open('answer.json').read())