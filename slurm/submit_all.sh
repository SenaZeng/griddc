#!/bin/bash
# 一键提交：准备背景状态 -> 作业阵列 -> 汇总。后一步在前一步成功后自动开始。
# 用法（在项目根目录、已激活 griddc 环境下）：bash slurm/submit_all.sh configs/rts24_base.yaml
set -euo pipefail
CONFIG=${1:?请给出配置文件路径}
MAX_PARALLEL=${2:-50}        # 同时运行的阵列元素上限
mkdir -p logs

N=$(python scripts/run_one.py --config "$CONFIG" --count)
echo "任务总数：$N"

J1=$(sbatch --parsable --export=ALL,CONFIG="$CONFIG" slurm/prepare.sbatch)
J2=$(sbatch --parsable --export=ALL,CONFIG="$CONFIG" --dependency=afterok:"$J1" \
     --array=0-$((N-1))%"$MAX_PARALLEL" slurm/array.sbatch)
J3=$(sbatch --parsable --export=ALL,CONFIG="$CONFIG" --dependency=afterany:"$J2" slurm/collect.sbatch)
echo "已提交：准备 $J1，阵列 $J2，汇总 $J3"
echo "查看进度：squeue -u \$USER"
