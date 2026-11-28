import subprocess
p=subprocess.run(['python','solve.py'],capture_output=True,text=True)
print(p.stdout[-1500:])
print('ERR',p.stderr[-1000:])
