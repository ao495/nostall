import pathlib
text=pathlib.Path('nostall_parallel_runner.py').read_text().splitlines()
for i,line in enumerate(text,1):
    if 3000<=i<=3200 and 'return' in line:
        print(i,line.strip())

