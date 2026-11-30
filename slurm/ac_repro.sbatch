#!/bin/bash
# 把只在开发环境里算过的结果在集群上重算（文档 19 第 6 节）。提交：sbatch slurm/ac_repro.sbatch
# 结果写到 results/ac_repro_<作业号>/（不被 git 跟踪，每次一个新目录）。
#SBATCH --job-name=acrepro
#SBATCH --account=hongmeilab
#SBATCH --partition=cpuPartition
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=8G
#SBATCH --time=02:00:00
#SBATCH --output=logs/%x_%j.out

set -euo pipefail
source /mnt/hpc/home/wanghongmei/anaconda3/etc/profile.d/conda.sh
conda activate griddc
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
git rev-parse --short HEAD
python scripts/ac_devonly_repro.py "results/ac_repro_${SLURM_JOB_ID}"
