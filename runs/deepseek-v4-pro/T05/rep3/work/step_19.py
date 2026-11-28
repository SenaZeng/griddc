import subprocess, os, json
r = subprocess.run(['python','solve.py'], capture_output=True, text=True, timeout=600)
print('stdout:', r.stdout)
print('stderr:', r.stderr)
print('answer:', open('answer.json', encoding='utf-8').read())
