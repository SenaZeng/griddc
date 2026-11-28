import numpy as np
d=np.load('model.npz')
for k in d.files:
    v=d[k]
    if np.isnan(v).any():
        print(k, 'NaN at', np.where(np.isnan(v))[0][:10])
