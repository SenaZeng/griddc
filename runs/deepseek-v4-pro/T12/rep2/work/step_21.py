import numpy as np
co=np.load('coeffs.npz')
for name in ['F_h1','F_x1','cont_Fh','cont_Fx']:
    arr=co[name]
    print(name, arr.shape, 'finite all', np.isfinite(arr).all(), 'nan', np.isnan(arr).sum())
print('cont types', co['cont_types'], 'indices', co['cont_indices'])