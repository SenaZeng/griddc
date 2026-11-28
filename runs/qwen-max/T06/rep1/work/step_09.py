import json, shutil
# keep a clean copy of the final solver script
shutil.copy('step_07.py', 'solve.py')
print(open('answer.json').read())