import subprocess, sys
p=subprocess.run([sys.executable,'solve.py'],capture_output=True,text=True,timeout=600)
print('return',p.returncode)
print(p.stdout[-2000:])
print(p.stderr[-2000:])
print(open('answer.json',encoding='utf-8').read())
