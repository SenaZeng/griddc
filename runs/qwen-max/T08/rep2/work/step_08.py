import subprocess
r = subprocess.run(['python','solve.py'], capture_output=True, text=True, timeout=500)
print(r.stdout, r.stderr)
print(open('answer.json').read())