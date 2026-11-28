s = open('solve.py').read()
old = """def apply(a, b, L, tag):
    global lo, hi, binding
    # |a + b*P| <= L  ->  interval
    for s in (1.0, -1.0):
        A = s*b; B = s*a - L   # A*P + B <= 0
        if abs(A) < 1e-12:
            if B > 1e-9:
                hi = min(hi, -1.0)  # infeasible
            continue
        pbound = -B/A
        if A > 0:
            if pbound < hi:
                hi = pbound; binding = (tag, 'upper')
        else:
            if pbound > lo:
                lo = pbound; binding = (tag, 'lower')
"""
new = """def apply(a, b, L, tag):
    global lo, hi, binding
    for k in range(len(a)):
        for s in (1.0, -1.0):
            A = s*b[k]; B = s*a[k] - L[k]   # A*P + B <= 0
            if abs(A) < 1e-12:
                if B > 1e-9:
                    hi = min(hi, -1.0)  # infeasible
                continue
            pbound = -B/A
            if A > 0:
                if pbound < hi:
                    hi = pbound; binding = (tag, branches[k][0]+'_'+str(branches[k][1]), 'upper')
            else:
                if pbound > lo:
                    lo = pbound; binding = (tag, branches[k][0]+'_'+str(branches[k][1]), 'lower')
"""
assert old in s
s = s.replace(old, new)
open('solve.py','w').write(s)
import subprocess
r = subprocess.run(['python','solve.py'], capture_output=True, text=True)
print(r.stdout)
print(r.stderr[-3000:] if r.stderr else '')