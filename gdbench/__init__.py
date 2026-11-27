"""GridDC-Bench：题目实例生成、标准答案（oracle）、独立校验器（verifier）、错误指纹与判分。

模块之间的关系：
  instance.py     生成题目文件（电网、机组表、限额表、负荷曲线）
  oracle.py       用 PTDF、开断分布因子和线性规划求标准答案
  verifier.py     独立校验：不使用 oracle 的任何计算逻辑，潮流由 pandapower.rundcpp 得到
  fingerprints.py 典型错法对应的错误答案
  grade.py        判分与错因匹配
  generate.py     按题型搜索满足门禁的变体，生成题目与答案
"""
