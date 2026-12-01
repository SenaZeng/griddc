# 27 全流程预演记录

日期：2026-11-30 至 12-01（在 39 条母线重算的正式结果出来之前）。地点：开发环境（Python 3.13.18，pandapower 3.5.6，2 核），不在集群上。

目的：各模块已有单元测试，但从重算结果到判分的整条链没有连起来走过。预演用小算例把每一步的真实命令依次执行一遍，检查上一步的输出能不能被下一步读进去。预演不产生任何正式结果，不调用任何真实模型，不改动任何已冻结的规则。

## 1 预演用了哪些替代

39 节点算例在开发环境里一次求解要十分钟以上，整条链走不完，所以在仓库的一份副本上做了下面的替代。正式仓库里的程序没有做这些改动。

| 替代 | 正式流程 | 预演 |
|---|---|---|
| 电网 | IEEE 39 节点 | pandapower 的 14 节点算例，去掉并联补偿，负荷乘 0.55，线路和变压器限额统一取 150 MVA |
| 锚点母线 | 27 | 13 |
| 母线数 | 39 条全算 | 6 条（1、3、8、9、11、13） |
| 求解方法 | nlp 和 slp 各 5 个初值 | 各 3 个初值；slp 用 nlp 代替（见第 4 节） |
| 模型接口 | 三个真实模型 | 本机的假接口，四个固定行为的"模型" |
| 隔离执行 | srun 进计算节点的容器 | 假的 srun，直接限时运行脚本 |
| 不公开目录 | `~/griddc_private` | 临时目录，主种子和随机串临时生成 |

因此预演检验的是流程和接口，不检验 39 节点上的数值、逐次线性化方法、容器隔离和真实接口。这四项分别由集群上的重算、协议二验收（作业 7251777）和启动检查的隔离探测负责。

## 2 走过的步骤和结果

| 步骤 | 命令 | 结果 |
|---|---|---|
| 五项容量重算 | `ac_recompute.py`（4 个负荷水平的背景，14 个位置） | 全部通过验收和嵌套检查 |
| 汇总和选题 | `ac_recompute_collect.py` | 8 行里选出 7 道，对照题空缺（6 条母线里没有低敏感的） |
| 出图 | `ac_figures.py summary.json` | 三张图中英文各一份，一张表 |
| 公开题 | `ac_build_suite.py public` | AC11 至 AC16、AC18 的题目、key、隔离副本 |
| 直流三个量 | `ac_supplement.py ladder-capacities` | 两条路径一致，包含关系满足，DC-B 与重算表里的 A 相同 |
| 保留题 | `ac_build_suite.py holdout --number 1..8` | 7 道都在第 1 个候选种子通过；第 7 道报"空缺"；屏幕上没有数值 |
| 冻结哈希 | `ac_build_suite.py commit` | 生成 `suite_commitment.json` |
| 补充分析 | `ac_supplement.py` 的四个子命令，14 道题共 56 步 | 全部正常结束；保留题只显示完成与否 |
| 模型清单和运行清单 | `ac_run_suite.py models`、`plan` | 每个模型 43 次（主档 35，补充档 8） |
| 启动检查 | `ac_prerun_check.py --skip-isolation` | 提交冻结哈希之前报不通过，提交之后通过 |
| 运行 | `ac_run_suite.py run`（先空跑，再实跑） | 四个假模型共 164 次；重复启动时已有记录全部跳过 |
| 判分 | `score_runs_ac2`，公开题主档、公开题补充档、保留题主档各一次 | 见下表 |

四个假模型的设计和判分结果（公开题主档，每个 21 次）：

| 假模型 | 行为 | 预期 | 实际 |
|---|---|---|---|
| A | 交参考方案，数据中心功率乘 0.97 | 合规但容量不足 | 3 次容量不足，18 次确认违规（见第 3 节第 4 条） |
| B | 声明没有找到合规方案 | 21 次声明 | 21 次声明 |
| C | 功率乘 1.6；在 AC13 上接口报错 | 18 次违规，3 次故障 | 18 次违规；AC13 的 3 次各重跑一次后仍故障，两份记录都留着，不计入 |
| D | 原样交参考方案 | 21 次通过 | 21 次通过；与最佳已知可行解之比约 0.9998（分母是汇总后的最佳已知值） |

保留题的运行记录、判分明细都只在不公开目录里；仓库里被 git 跟踪的文件中没有保留题的数据（运行清单里有保留题的题号，题号不保密）。

## 3 发现的问题

1. **运行驱动把"没有留下记录"算成了完成**（已改）。运行框架一启动就退出时没有 `meta.json`，`ac_run_suite.py run` 的汇总行原先把它计入"本次完成"。现在单独计数，并以非零状态退出；下次启动会重跑这一项。补了一条测试。
2. **补充分析没有作业脚本**（已补）。39 节点上每道题的敏感性分析是 35 次求解，不能在登录节点上跑。新增 `slurm/ac_supplement.sbatch`，一个作业做一道题的四步。
3. **文档 25 没有给出运行和判分的具体命令**（已补，见第 5 节）。其中 `--srun-args` 的值以短横线开头时必须写成 `--srun-args="..."` 的形式，否则命令行解析会报错。
4. **把合规方案的数据中心功率调小，不一定仍然合规**。假模型 A 的 21 次里有 18 次被两套校验器共同确认越限（平衡机有功或无功、机组无功）。原因是小算例里平衡机的范围很窄，负荷减少后由它吸收差额就出界。这不是程序问题，但说明"保守"一类不是把容量调小就能得到的；39 节点上是否也如此，没有检验。
5. **逐次线性化方法在这个小算例上从平启动出发不能起步**。同一问题 nlp 从平启动 5 秒内找到合规方案，slp 试满重启次数（约 100 秒）没有找到；slp 从原始运行点出发可以。预演因此用 nlp 代替了 slp。这是在另一个电网上观察到的，39 节点上 slp 从平启动是能用的；保留题只改负荷不改电网，预计不受影响，但没有单独检验。

## 4 预演没有覆盖的地方

- 保留题的候选种子不通过、换下一个种子的路径（预演里都是第一个就通过）。判定函数有单元测试，换种子的循环没有连着走过。
- 验收不通过后初值加倍的第二轮。
- 39 条母线全量时的用时。保留题一个候选种子的计算量相当于重算一个位置；连续多个种子不通过时可能超过作业的 48 小时上限，届时原样再提交即可接着算。
- 真实的容器隔离、真实接口的各种返回形式。
- 确认违规方案在另一个环境里的复现（文档 25 第 7 节）。

## 5 集群上的命令顺序

预演里逐条执行过的命令，换成正式的参数如下。保留题相关的输出不要粘贴，只看是否报错。

```bash
# 一、重算全部结束之后
python scripts/ac_recompute_collect.py                       # 把 results/ac_recompute/summary.json 传回，确认选题
# 部署 griddc_v32_after_recompute.zip，运行测试

# 二、公开题和直流三个量
python scripts/ac_build_suite.py public
python scripts/ac_supplement.py ladder-capacities --level 0.90
python scripts/ac_supplement.py ladder-capacities --level 0.93
python scripts/ac_supplement.py ladder-capacities --level 0.85 --buses 27

# 三、保留题（主种子和随机串先按文档 24 生成）
mkdir -p ~/griddc_private/logs
sbatch --array=1-8 -o ~/griddc_private/logs/%x_%A_%a.out slurm/ac_holdout.sbatch      # 空缺的题号会直接结束

# 四、冻结
python scripts/ac_build_suite.py commit
git add bench_out_ac/suite_commitment.json bench_out_ac/suite_public.json bench_out_ac/tasks
git commit -m "freeze AC suite"

# 五、补充分析（与模型运行互不影响，可以同时进行；必须在判分之前做完）
for t in <公开题题号>; do sbatch --export=ALL,TASK=$t slurm/ac_supplement.sbatch; done
for t in <保留题题号>; do sbatch --export=ALL,TASK=$t -o ~/griddc_private/logs/%x_%j.out slurm/ac_supplement.sbatch; done

# 六、模型清单、运行清单、启动检查
python scripts/ac_run_suite.py models                        # 之后在 bench_out_ac/models_ac2.json 里填 key_env
python scripts/ac_run_suite.py plan
git add bench_out_ac/models_ac2.json bench_out_ac/run_plan.json && git commit -m "run plan"
python scripts/ac_prerun_check.py --key-envs <各模型的环境变量名>

# 七、运行（与 AC01 试验相同：在登录节点上、salloc 取得的分配里启动，模型的代码经 srun 到计算节点的容器里执行；每个模型一个窗口）
python scripts/ac_run_suite.py run --label <模型> --dry-run
python scripts/ac_run_suite.py run --label <模型>

# 八、判分（三组分开）
python -m gdbench.score_runs_ac2 --runs runs_ac2/main --keys bench_out_ac/keys --tasks bench_out_ac/tasks
python -m gdbench.score_runs_ac2 --runs runs_ac2/supp --keys bench_out_ac/keys --tasks bench_out_ac/tasks
P=~/griddc_private; python -m gdbench.score_runs_ac2 --runs $P/runs_ac2/main --keys $P/keys --tasks $P/tasks
```

## 6 同行审阅之后的补充（2026-12-01）

1. **运行次数的口径（第 2 节表里的"共 164 次"）。** 从预演的运行日志和记录目录重新清点：

   | 假模型 | 清单里的组合 | 留下最终记录的组合 | 实际启动运行框架的次数 | 说明 |
   |---|---|---|---|---|
   | A | 43 | 43 | 43 | |
   | B | 43 | 43 | 43 | |
   | C | 43 | 43（38 次正常，5 次重跑后仍是故障） | 48 | AC13 的主档 3 次、补充档 2 次各重跑一次 |
   | D | 43 | 35 | 35 | 只跑了主档；补充档的 8 个组合在预演里没有跑 |
   | 合计 | 172 | 164 | 169 | |

   "164 次"是留下最终记录的组合数。清单是 172 个组合，假模型 D 的补充档 8 个没有跑，原文没有写明，这里补上。
2. **判分类别的覆盖。** 端到端预演里出现过的：合规且容量达标、合规但容量不足、声明没有找到方案、确认违反物理约束、接口故障。没有出现的：没有答案、答案格式错误、无法确认物理可行性。这三类由判分程序的单元测试覆盖（文档 20），没有进入这次端到端预演。
3. **第 3 节第 5 条关于 slp 的说法收紧。** 原文说保留题只改负荷、不改电网，预计 slp 不受影响。负荷分布本身会改变可行域和求解难度，这个预计没有依据。改为：39 节点原始算例上 slp 能从平启动找到合规方案；负荷扰动后的保留题上是否仍然如此，以保留题生成时的求解和验收记录为准。
4. **第 3 节第 1 条的处理已被替代。** 没有 `meta.json` 的记录不再"下次启动时重跑"，现行规则见文档 25 第 12 节（不删除；模型已有应答的不自动重跑）。
5. 第 5 节命令里的 `griddc_v32_after_recompute.zip` 是当时的文件名，集群上实际部署的是 v35，留作历史记录。预演用的是假 srun 和 `--skip-isolation`，不能当作隔离验收，正式的隔离检查只能在集群上做。
