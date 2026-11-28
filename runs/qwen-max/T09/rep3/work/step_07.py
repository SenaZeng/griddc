import numpy as np, pandas as pd, json
d=np.load('coef.npz'); a,b,L,h=d['a'],d['b'],d['L'],d['h']
lim=pd.read_csv('limits.csv')
rigid=372.29557623638283
fl=a[:,None]*h[None,:]+b[:,None]*rigid
ratio=np.abs(fl)/L[:,None]
idx=np.unravel_index(np.argmax(ratio),ratio.shape)
print('rigid binding:', lim.branch_id[idx[0]], 'hour', idx[1]+1, 'h', h[idx[1]], 'flow', fl[idx], 'limit', L[idx[0]])
print('a,b for line_0:', a[0], b[0])
# final answer
ans={"value": 374.0071170111296, "rigid_value": 372.29557623638283}
json.dump(ans, open('answer.json','w'), indent=1)
print(open('answer.json').read())