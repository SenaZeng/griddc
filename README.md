# GridDC 阶段 0：数据中心大负荷并网的刚性与柔性接入容量

在一个标准电网算例上回答一个问题：

> 某条母线最多能接入多大的数据中心？如果数据中心愿意在少数小时推迟一部分任务，又能接入多大？

同一套代码在笔记本和集群上都能运行，只改配置文件，不改程序。

## 一、方法概要

1. **直流潮流 + 线性规划求容量。** 线路潮流对接入功率是线性的，所以每个小时的所有线路限额和发电充裕性约束，可以合并成一个数：该小时最多能接多少兆瓦，称为"小时裕度" U(t)。
2. **刚性容量** = 全年 8736 个 U(t) 中的最小值。
3. **柔性容量** = 一个线性规划：允许在紧张时段推迟一部分任务，之后补算回来，求最大的额定容量。
4. **交流潮流抽查。** 对最紧张的若干小时用 pandapower 跑交流潮流，核对线路负载率和电压。

主要假设（都写在 `configs/` 里，可改）：

| 假设 | 当前设定 | 说明 |
|---|---|---|
| 算例 | IEEE RTS-24 | 带线路限额和全年标准负荷曲线 |
| 发电跟随规则 | 按装机容量比例分担 | 最重要的假设，后续应与经济调度对比 |
| 无功修正 | 按峰值无功下调支路有功限额 | 弥补直流潮流看不到无功 |
| N-1 | 未考虑 | 下一步加入 |
| 数据中心负荷 | 额定值恒定，只有任务层可调 | 热力层、电池层留待扩展 |

柔性模型的参数：`eps` 年度可推迟电量占比，`phi` 可推迟任务占比，`rho` 补算余量，`deadline_h` 最长推迟小时数。

## 二、目录结构

```
configs/        实验配置（算例、参数网格）
griddc/
  profiles.py   RTS 全年负荷曲线
  network.py    载入算例，生成并缓存背景状态
  capacity.py   小时裕度、刚性容量、柔性容量
  verify.py     交流潮流抽查
  tasks.py      参数网格展开、单任务执行、结果保存
scripts/
  prepare.py    第 1 步：生成背景状态
  run_one.py    第 2 步：运行单个任务
  collect.py    第 3 步：汇总结果
  run_local.py  本机一次跑完全部任务
slurm/          集群作业脚本
tests/          自动测试
```

## 三、环境安装（笔记本和集群相同）

```bash
conda env create -f environment.yml
conda activate griddc
pytest -q            # 应显示 5 passed
```

集群上通常要先加载 conda 模块，例如 `module load conda` 或 `module load anaconda`，具体名称用 `module avail` 查看。
建议把环境装在自己的项目目录或 scratch 目录，不要装在容量很小的 home 目录。

## 四、在笔记本上运行

```bash
python scripts/run_local.py --config configs/rts24_base.yaml --jobs 4
python scripts/collect.py   --config configs/rts24_base.yaml
# 结果在 results/rts24_base/summary.csv
```

## 五、在集群上运行（Slurm）

1. 把 `slurm/*.sbatch` 里的 `CHANGE_ME` 改成你的账户名和分区名。
2. 在登录节点上、项目根目录下执行：

```bash
conda activate griddc
bash slurm/submit_all.sh configs/rts24_base.yaml
```

它会依次提交三个作业：生成背景状态、作业阵列（每个任务一个元素）、汇总。
用 `squeue -u $USER` 看进度，日志在 `logs/`。

如果个别任务失败，`collect.py` 会列出缺失的任务编号，可以单独补交：

```bash
sbatch --export=ALL,CONFIG=configs/rts24_base.yaml --array=3,17 slurm/array.sbatch
```

注意：登录节点只用来提交作业，不要在上面直接运行计算。

## 六、换算例、换参数

复制一份配置文件，修改后用新文件名运行即可。常用的改动：

- `network.load_scale` / `network.rating_scale`：把算例"压紧"，让线路约束更早起作用。
- `network.reserve_margin`：保留发电备用。
- `grid.buses`：只算指定母线。
- `grid.eps`、`phi`、`rho`、`deadline_h`：写成列表即可扫描多组参数。

## 七、结果表的主要列

| 列 | 含义 |
|---|---|
| `p_rigid_mw` | 刚性接入容量 |
| `rigid_binding` | 卡住刚性容量的约束（某条线路，或发电充裕性） |
| `p_flex_mw` | 柔性接入容量 |
| `gain_pct` | 柔性比刚性多出的百分比 |
| `hours_deferred` | 全年发生任务推迟的小时数 |
| `hours_network_binding` | 全年中由线路（而非发电充裕性）决定裕度的小时数 |
| `rigid_ac_ok` / `flex_ac_ok` | 交流抽查是否通过 |
| `*_ac_max_line_pct`、`*_ac_vm_min` | 抽查中的最大线路负载率、最低电压 |

## 八、已知局限

- 负荷曲线的三张系数表是转录的，正式使用前应对照 RTS 原始文献核对。
- 直流近似偏乐观，无功修正只是一阶处理；交流抽查不通过的母线，其容量需要进一步下调。
- 未做 N-1 校核，结果不能直接当作并网研究结论。
- 截止时间用"积压电量上限"近似，没有逐个任务跟踪。
