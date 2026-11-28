import re
s = open('solve.py').read()
old = """    if out is not None:
        i = int(out.split('_')[1])
        n.line.at[i, 'in_service'] = False if out.startswith('line_') else True
        n.trafo.at[i, 'in_service'] = False if out.startswith('trafo_') else True"""
new = """    if out is not None:
        i = int(out.split('_')[1])
        if out.startswith('line_'):
            n.line.at[i, 'in_service'] = False
        else:
            n.trafo.at[i, 'in_service'] = False"""
assert old in s
open('solve.py','w').write(s.replace(old,new))
import subprocess, time
t=time.time()
r = subprocess.run(['python','solve.py'],capture_output=True,text=True)
print('time', time.time()-t)
print(r.stdout[-3000:]); print('ERR', r.stderr[-1000:])
print(open('answer.json').read())
