import subprocess, os
res = subprocess.run(['python','solve.py'], capture_output=True, text=True)
print(res.stdout)
print(res.stderr)
print(open('answer.json').read())
