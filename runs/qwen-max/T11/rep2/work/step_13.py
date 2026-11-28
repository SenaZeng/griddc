# Consolidated solve script (same method as the step logs) kept for reference
code = '''
# T11 solution approach:
# 1) DC flow is linear: with Rule A proportional dispatch, every branch flow = h*A_b + x*B_b,
#    where x = P - d(t) + r(t) is the data-center draw. A_b, B_b obtained with pandapower.rundcpp
#    for unit scenarios (h=1,x=0) and (h=0,x=1), for base case and every non-islanding N-1 outage.
# 2) Per hour, intersect |h*A_b + x*B_b| <= limit over all branches/scenarios -> x in [lo_t, hi_t].
# 3) LP (scipy HiGHS): min sum d(t) s.t. x_t in [lo_t,hi_t], 0<=d<=0.3P, 0<=r<=0.15P,
#    C(t-6)<=R(t)<=C(t), R(T)=C(T). Small safety margins (1e-5 MW branch, 1e-4 MWh backlog).
# Result: total deferred energy = 235.507074 MWh (LP optimum ~235.5009 without margins).
# Verified with full pandapower rundcpp for all 168 hours x 38 scenarios: all limits satisfied.
'''
open('solve_notes.py','w').write(code)
import json
a=json.load(open('answer.json'))
print(len(a['d']), len(a['r']), sum(a['d']), sum(a['r']))