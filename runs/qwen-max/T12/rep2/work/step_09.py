import json, shutil
phi = json.load(open('phi_result.json'))['phi']
json.dump({"value": round(phi, 10)}, open('answer.json','w'))
print(open('answer.json').read())
# consolidated solver script for the record
src = '''"""T12 solver: min deferral ratio phi for data center (P=157.3 MW, bus 7).
Method: DC flows are linear in (h, x): f = a*h + b*x per branch/scenario
(coefficients from pandapower.rundcpp at (h=1,x=0) and (h=0,x=1)).
Per-hour feasible x interval from normal + all connected N-1 emergency limits.
LP (scipy/HiGHS): min phi s.t. x(t)=P-d(t)+r(t) in [lo,hi], 0<=d<=phi*P,
0<=r<=0.15P, C(t-6)<=R(t)<=C(t), R(T)=C(T). See step_06/07/08 for full code.
Result: phi = 0.05667611290773597
"""'''
open('solve_summary.py','w').write(src)