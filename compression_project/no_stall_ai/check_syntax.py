import ast
import sys

try:
    with open('no_stall/zero_token_v2.py', encoding='utf-8') as f:
        content = f.read()
    ast.parse(content)
    print('Syntax OK')
except SyntaxError as e:
    print(f'SyntaxError at line {e.lineno}: {e.msg}')
    if e.text:
        print(f'Text: {e.text.strip()}')
    sys.exit(1)




