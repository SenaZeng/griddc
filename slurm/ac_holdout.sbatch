#!/bin/bash
# 保留题：为第 N 道公开题依次试候选种子（文档 13 第 4 节；文档 24）。一个数组元素对应一道公开题。
# 日志必须写到仓库之外的不公开目录，所以输出路径在提交时用命令行给出：
#   mkdir -p ~/griddc_private/logs
#   sbatch --array=1-8 -o ~/griddc_private/logs/%x_%A_%a.out slurm/ac_holdout.sbatch
# 空缺的公开题对应的元素会直接报"空缺"并结束。中断或超时后原样再提交即可接着算。
#SBATCH --job-name=acholdout
#SBATCH --account=hongmeilab
#SBATCH --partition=cpuPartition
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=16G
#SBATCH --time=48:00:00

set -euo pipefail
source /mnt/hpc/home/wanghongmei/anaconda3/etc/profile.d/conda.sh
conda activate griddc
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python scripts/ac_build_suite.py holdout --number "$SLURM_ARRAY_TASK_ID" --workers 8
echo "== 完成 =="
