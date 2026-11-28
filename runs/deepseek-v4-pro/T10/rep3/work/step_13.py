import scipy
print(scipy.__version__)
from scipy.optimize import linprog
import numpy as np
# small test
res=linprog(c=[-1], A_ub=[[1]], b_ub=[2], bounds=[(0,None)], method='highs')
print(res)
