import numpy as np, pandas as pd
from scipy.sparse import lil_matrix, csr_matrix, hstack, vstack
from scipy.optimize import linprog
import time

bounds = np.load('bounds.npz')
ub = bounds['ub']; lb = bounds['lb']; h = bounds['h']
T = len(ub)
eps = 0.001
phi = 0.3
rho = 0.15

# variable ordering: 0: P, 1..T: d_t, T+1..2T: r_t
n = 1 + 2*T
# objective minimize -P
c = np.zeros(n); c[0] = -1.0

# Build A_ub, b_ub as sparse lists
rows=[]; cols=[]; vals=[]; b_ub=[]
def add_row(cols_idx, vals_idx, b):
    # cols_idx list, vals list
    rows.extend([len(b_ub)]*len(cols_idx))
    cols.extend(cols_idx); vals.extend(vals_idx); b_ub.append(b)

# flow upper: P - d_t + r_t <= ub_t -> d_t - r_t - P <= -ub_t
for t in range(T):
    add_row([0, 1+t, 1+T+t], [-1.0, 1.0, -1.0], -ub[t])
# d upper: d_t <= phi P -> d_t - phi P <=0
for t in range(T):
    add_row([0, 1+t], [-phi, 1.0], 0.0)
# r upper: r_t <= rho P
for t in range(T):
    add_row([0, 1+T+t], [-rho, 1.0], 0.0)
# cumulative R_t <= C_t: sum r_s - sum d_s <=0
# For efficiency, build sparse via rows (could incremental) but T=8736 fine if we create each row.
# We'll use lists directly.
for t in range(T):
    # use prefix? Instead we add constraints for each t with all indices; could be O(T^2) if naive. Use prefix variable? But variables already d,r. We can create constraints with vectors of length t, total nnz O(T^2)=76M too big.
    pass

print('T', T)
print('will use alternative prefix formulation')
