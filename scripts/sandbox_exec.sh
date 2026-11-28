#!/bin/bash
# 在隔离容器里运行被测模型写的一段代码。由试测循环调用，可以在登录节点上直接执行，也可以经 srun 在计算节点上执行。
# 用法：sandbox_exec.sh <Python 环境目录> <工作目录> <脚本文件名> <限时秒数> <线程数>
# 限时从模型的代码真正开始运行时算起，不含 Slurm 排队和容器启动；到时先发终止信号，10 秒后强制结束，连同它启动的子进程。
# 超时的退出码是 124（或被强制结束时的 137）。
# 容器里只有三样东西：系统的 /usr（只读）、Python 环境（只读）、当前这道题的工作目录（可写）。
# --containall --cleanenv --no-home：不带入宿主机的环境变量（密钥在环境变量里）、不挂载主目录（答案和其他题目在主目录里）。
set -u
ENVP=$1; WORK=$2; SCRIPT=$3; LIMIT=${4:-600}; THREADS=${5:-4}
R=/tmp/${USER:-user}-rootfs
if [ ! -d "$R/usr" ]; then
  mkdir -p "$R"/{usr,etc,proc,sys,dev,tmp,var/tmp,work,env}
  for l in bin sbin lib lib64; do [ -e "$R/$l" ] || ln -s "usr/$l" "$R/$l"; done
  touch "$R"/etc/{passwd,group,resolv.conf,hosts,localtime}
fi
export SINGULARITYENV_PREPEND_PATH=/env/bin SINGULARITYENV_PYTHONWARNINGS=ignore \
       SINGULARITYENV_OMP_NUM_THREADS=$THREADS SINGULARITYENV_OPENBLAS_NUM_THREADS=$THREADS SINGULARITYENV_MKL_NUM_THREADS=$THREADS
exec singularity exec --containall --cleanenv --no-home --pwd /work \
  --bind /usr:/usr:ro --bind "$WORK":/work --bind "$ENVP":/env:ro "$R" \
  /usr/bin/timeout --signal=TERM --kill-after=10 "$LIMIT" /env/bin/python "$SCRIPT"
