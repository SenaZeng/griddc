#!/bin/bash
# 作业阵列：每个阵列元素运行一个任务。由 submit_all.sh 提交，阵列范围在提交时指定。
#SBATCH --job-name=griddc
#SBATCH --account=hongmeilab
#SBATCH --partition=cpuPartition
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --time=00:30:00
#SBATCH --output=logs/%x_%A_%a.out

set -euo pipefail

source /mnt/hpc/home/wanghongmei/anaconda3/etc/profile.d/conda.sh
conda activate griddc

# 每个任务只用 1 个核，避免数值库抢占多核
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1

python scripts/run_one.py --config "$CONFIG" --task-id "$SLURM_ARRAY_TASK_ID"
