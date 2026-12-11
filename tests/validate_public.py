"""Check the distributable file set without reading or printing private data."""
import json
import re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SKIP={'.git','.private','.upstream','__pycache__'}
ALLOWED={'.md','.py','.mjs','.ps1','.sh','.json','.patch','.yml','.yaml'}
PATTERNS=[re.compile(r'gh[pousr]_[A-Za-z0-9]{30,}'),re.compile(r'github_pat_[A-Za-z0-9_]{40,}'),
          re.compile(r'sk-[A-Za-z0-9_-]{25,}'),re.compile(r'eyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{15,}'),
          re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----')]
def check():
    failures=[]
    files=[]
    for path in ROOT.rglob('*'):
        if any(part in SKIP for part in path.relative_to(ROOT).parts):continue
        if not path.is_file():continue
        relative=path.relative_to(ROOT).as_posix()
        if relative=='config.local.json':continue
        if path.name=='.env' or (path.name.startswith('.env.') and path.name!='.env.example'):
            failures.append(relative+': private environment file')
            continue
        if path.suffix not in ALLOWED and relative not in ['LICENSE','.gitignore','.gitattributes','.env.example','scripts/pg_dump','scripts/pg_restore']:
            failures.append(relative+': unexpected file type')
            continue
        text=path.read_text(encoding='utf-8-sig')
        if any(pattern.search(text) for pattern in PATTERNS):failures.append(relative+': possible secret')
        if any(part in ['vms','data','.local'] for part in path.relative_to(ROOT).parts):failures.append(relative+': runtime directory')
        files.append(relative)
    lock=json.loads((ROOT/'upstream.lock.json').read_text())
    if lock['commit']!='018a822e611ba5698321b69590b4444b6f767179':failures.append('Unexpected upstream commit')
    for path in ['README.md','NOTICE.md','LICENSE','patches/local-practice.patch','VALIDATION.md']:
        if not (ROOT/path).is_file():failures.append('Missing '+path)
    if failures:raise RuntimeError('\n'.join(failures))
    return files

if __name__=='__main__':
    files=check()
    print(json.dumps(dict(checked_files=len(files),secret_pattern_scan='passed',runtime_files='excluded')))
