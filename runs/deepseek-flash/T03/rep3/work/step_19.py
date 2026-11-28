import re, json
s=open('solve.py').read()
s=s.replace("ans = float(min(hi, max(lo, 0.0)))", "assert max(lo, 0.0) <= hi + 1e-9, 'infeasible'\nans = float(hi)")
open('solve.py','w').write(s)
exec(compile(s,'solve.py','exec'))
print(json.load(open('answer.json')))
