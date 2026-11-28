s=open('solve.py').read().replace('p = pmax * (Ltot + Pdc) / Pt ','p = pmax * (Ltot + Pdc) / Ptot')
open('solve.py','w').write(s)
import subprocess
r=subprocess.run(['python','solve.py'],capture_output=True,text=True)
print('OUT:',r.stdout); print('ERR:',r.stderr[-1500:])
print(open('answer.json').read())