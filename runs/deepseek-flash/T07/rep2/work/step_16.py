import subprocess
print(subprocess.run(['python','solver.py'],capture_output=True,text=True).stdout)
print(open('answer.json').read())
