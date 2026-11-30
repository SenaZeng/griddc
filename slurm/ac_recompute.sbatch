#!/bin/bash
# 39 条母线五项容量重算（文档 13 开工顺序第 4 条；执行定义见文档 23）。一个数组元素算一条母线。
# 提交：LEVEL=0.90 sbatch --export=ALL,LEVEL=0.90 slurm/ac_recompute.sbatch
# 只算个别母线：sbatch --array=27 --export=ALL,LEVEL=0.85 slurm/ac_recompute.sbatch
# 中断或超时后原样再提交一次即可，已算完的求解会跳过。
#SBATCH --job-name=acrecomp
#SBATCH --account=hongmeilab
#SBATCH --partition=cpuPartition
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=16G
#SBATCH --time=24:00:00
#SBATCH --array=0-38%10
#SBATCH --output=logs/%x_%A_%a.out

set -euo pipefail
source /mnt/hpc/home/wanghongmei/anaconda3/etc/profile.d/conda.sh
conda activate griddc
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
: "${LEVEL:?需要用 --export=ALL,LEVEL=0.90 指定负荷水平}"
python scripts/ac_recompute.py --level "$LEVEL" --bus "$SLURM_ARRAY_TASK_ID" --workers 8 --out results/ac_recompute
echo "== 完成 =="
