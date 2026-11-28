import numpy as np
Kpi=np.load('K.npy')
Kt=np.load('K_t.npy')
print('diff max', np.max(np.abs(Kpi-Kt)))
print('diff lines 33+', np.max(np.abs(Kpi[33:]-Kt[33:])))
print('Kpi trafo rows\n', Kpi[33:])
print('Kt trafo rows\n', Kt[33:])
