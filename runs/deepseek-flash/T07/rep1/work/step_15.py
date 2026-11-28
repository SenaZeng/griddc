import subprocess
r=subprocess.run(['python','solve.py'],capture_output=True,text=True)
print(r.stdout, r.stderr[-2000:])
print(open('answer.json').read())
