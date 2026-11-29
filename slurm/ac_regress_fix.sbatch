#!/bin/bash
# 解析导数方法修复后，AC01 的完整 10 次回归验收（文档 14 补记二）。结果写到新目录，不覆盖上一次的记录。提交：sbatch slurm/ac_regress_fix.sbatch
#SBATCH --job-name=acregfix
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
python scripts/ac_regress.py bench_out_ac/tasks/AC01 results/ac_regress/AC01_after_nlp_fix --workers 8 --min-dc 274.80
