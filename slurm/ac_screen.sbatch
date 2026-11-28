#!/bin/bash
# 交流题选母线：每个阵列元素筛一条母线（三个容量对照）。
# 提交：cd ~/griddc && mkdir -p logs && sbatch --array=0-38 slurm/ac_screen.sbatch
#SBATCH --job-name=acscreen
#SBATCH --account=hongmeilab
#SBATCH --partition=cpuPartition
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --time=03:00:00
#SBATCH --output=logs/%x_%A_%a.out

set -euo pipefail
source /mnt/hpc/home/wanghongmei/anaconda3/etc/profile.d/conda.sh
conda activate griddc
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python scripts/ac_screen.py "$SLURM_ARRAY_TASK_ID" results/ac_screen
