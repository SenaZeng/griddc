#!/bin/bash
# 候选母线复核。提交：sbatch --array=<母线索引列表，如 11,14,27> slurm/ac_candidate.sbatch
#SBATCH --job-name=accand
#SBATCH --account=hongmeilab
#SBATCH --partition=cpuPartition
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --time=06:00:00
#SBATCH --output=logs/%x_%A_%a.out

set -euo pipefail
source /mnt/hpc/home/wanghongmei/anaconda3/etc/profile.d/conda.sh
conda activate griddc
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python scripts/ac_candidate.py "$SLURM_ARRAY_TASK_ID" results/ac_screen
