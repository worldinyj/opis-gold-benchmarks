import ast, nbformat
nb = nbformat.read('/workspace/colab_qlora/gemma4_e4b_qlora_colab.ipynb', as_version=4)
nbformat.validate(nb)
n = 0
for c in nb.cells:
    if c.cell_type == 'code':
        src = '\n'.join(l for l in c.source.splitlines() if not l.lstrip().startswith(('!', '%')))
        ast.parse(src); n += 1
print('nb valid, code cells parse:', n)
