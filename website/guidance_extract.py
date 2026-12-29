from pathlib import Path
import hashlib
import re
import sys

def resources(text):
    index = re.findall(
        r'^(?:资源 |Resource )(\d{3})[^\n]*\n[^\n]*\n'
        r'　　(?:存名：|Stored name: )(\S+).*?(?:字节：|Bytes: )(\d+) *\n'
        r'　　SHA-256[:：] *([a-f0-9]{64})', text, re.M)
    blocks = re.findall(
        r'^(?:【资源 |\\?\[Resource )(\d{3})(?: 起】| start\\?\])\n\n'
        r'~~~(python|text)\n(.*?)^~~~\n\n'
        r'(?:【资源 \1 止】|\\?\[Resource \1 end\\?\])$', text, re.M | re.S)
    ids = [f'{n:03}' for n in range(1, 396)]
    if [i[0] for i in index] != ids or [b[0] for b in blocks] != ids:
        raise ValueError('Expected resources 001–395 in the original 54.md')
    files = {}
    for (num, name, size, digest), (_, kind, body) in zip(index, blocks):
        path = Path(name.replace(r'\_', '_'))
        data = body.encode('utf-8')
        if (path.parts[0] not in ('work', 'extra') or '..' in path.parts
                or path in files or path.suffix != ('.py' if kind == 'python' else '.txt')):
            raise ValueError(name)
        if len(data) != int(size) or hashlib.sha256(data).hexdigest() != digest:
            raise ValueError('Check failed for ' + num)
        files[path] = data
    return files

if __name__ == '__main__':
    files = resources(Path(sys.argv[1]).read_text(encoding='utf-8-sig'))
    for folder in ('work', 'extra'):
        Path(folder).mkdir()
    for path, data in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as output:
            output.write(data)
    print('395/395 OK')
