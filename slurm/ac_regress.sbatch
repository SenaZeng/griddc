#!/bin/bash
# 参考解程序在 AC01 上的回归验收（文档 13 第 2 节）。提交：sbatch slurm/ac_regress.sbatch
#SBATCH --job-name=acregress
#SBATCH --account=hongmeilab
#SBATCH --partition=cpuPartition
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=8G
#SBATCH --time=04:00:00
#SBATCH --output=logs/%x_%j.out

set -euo pipefail
source /mnt/hpc/home/wanghongmei/anaconda3/etc/profile.d/conda.sh
conda activate griddc
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python scripts/ac_regress.py bench_out_ac/tasks/AC01 results/ac_regress/AC01 --workers 8 --min-dc 274.80
