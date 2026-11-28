s=open('solve.py').read().replace("'/Pt >= 0.999'","").replace("if (Ltot + Pmax)/Pt >= 0.999:","if (Ltot + Pmax)/Ptot >= 0.999:").replace("'gen ratio', (Ltot+Pmax)/Pt)","'gen ratio', (Ltot+Pmax)/Ptot)")
open('solve.py','w').write(s)
print([l for l in s.split('\n') if 'Pt' in l])
import subprocess
r=subprocess.run(['python','solve.py'],capture_output=True,text=True)
print('OUT:',r.stdout); print('ERR:',r.stderr[-1500:])
print(open('answer.json').read())