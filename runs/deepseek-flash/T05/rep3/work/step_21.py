import subprocess
r=subprocess.run(['python','solve.py'],capture_output=True,text=True)
print('OUT:',r.stdout)
print('ERR:',r.stderr[-2000:])
print(open('answer.json').read())