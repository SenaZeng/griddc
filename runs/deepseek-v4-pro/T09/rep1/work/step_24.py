import numpy as np
d=np.load('coeffs.npz')
print(d['line_b'][0], d['trafo_b'][0])
print(d['line_a'][0], d['trafo_a'][0])
