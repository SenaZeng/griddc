import pandas as pd
lim=pd.read_csv('limits.csv')
line=lim[lim.branch_id.str.startswith('line_')].copy(); trafo=lim[lim.branch_id.str.startswith('trafo_')].copy()
line['idx']=line.branch_id.str.split('_').str[1].astype(int); trafo['idx']=trafo.branch_id.str.split('_').str[1].astype(int)
print(sorted(line.idx.tolist()))
print(sorted(trafo.idx.tolist()))
print(len(line), len(trafo))
