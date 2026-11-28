import pandas as pd, numpy as np
res=pd.read_csv('q_bounds.csv')
P=158.4
res['q_min']=np.maximum(P*0.7, res.lb)
res['q_max']=np.minimum(P*1.15, res.ub)
res['deficit']=P-res.q_max
print(res[res.deficit>0].to_string())
print('sum positive deficits', res.deficit[res.deficit>0].sum())
print('max deficit', res.deficit.max())
