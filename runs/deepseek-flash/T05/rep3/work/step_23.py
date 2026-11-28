s=open('solve.py').read().replace('Pmax = Pt - Ltot','Pmax = Ptot - Ltot')
open('solve.py','w').write(s)
import subprocess
r=subprocess.run(['python','solve.py'],capture_output=True,text=True)
print('OUT:',r.stdout); print('ERR:',r.stderr[-1500:])
print(open('answer.json').read())