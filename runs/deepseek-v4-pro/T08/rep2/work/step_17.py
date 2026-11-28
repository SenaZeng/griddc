import numpy as np
s=0.08810572687220031
F0=124.22241189427314
L=131.075
U18=(L-1.0*F0)/s
U17=(L-0.99*F0)/s
P=(U17+2*U18)/2.4
print(U17, U18, P)
print('P from lp diff', P - 103.09577864588731)
# Maybe hour20 also U? U20 = (L - 0.96*F0)/s =134.17, not binding.
# But hour17 line_9 upper slack? Check if with Xdc=U17 exact.
