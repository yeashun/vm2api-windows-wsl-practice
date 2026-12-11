"""Private local state and authenticated panel access. Never print secrets."""
import json
import shlex
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
PRIVATE=ROOT/'.private'

def config():
    return json.loads((PRIVATE/'config.json').read_text(encoding='utf-8-sig'))

def env():
    return dict(line.split('=',1) for line in (PRIVATE/'runtime.env').read_text(encoding='utf-8-sig').splitlines()
                if '=' in line and not line.lstrip().startswith('#'))

def save(path,value):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    staged=path.with_name(path.name+'.tmp')
    staged.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    staged.replace(path)

def panel(path,method='GET',body=None,key=None,timeout=60):
    cfg=config()
    request=urllib.request.Request('http://127.0.0.1:'+str(cfg['port'])+path,method=method,
        data=None if body is None else json.dumps(body).encode(),headers={
            'Authorization':'Bearer '+(key or env()['VM2API_API_KEY']),'Content-Type':'application/json'})
    http=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with http.open(request,timeout=timeout) as response:result=json.load(response)
    except urllib.error.HTTPError as error:
        raise RuntimeError('Panel request failed: HTTP '+str(error.code)+' '+path) from None
    if result.get('ok') is False:raise RuntimeError('Panel rejected '+path)
    return result

def linux(command,timeout=120):
    result=subprocess.run(['wsl.exe','-d',config()['distribution'],'-u','root','--exec','bash','-lc',command],
        capture_output=True,timeout=timeout)
    if result.returncode:raise RuntimeError('WSL command failed; inspect this installation locally')
    return result.stdout.decode('utf-8',errors='replace').strip()

def linux_path(path):
    return linux('wslpath -a -u '+shlex.quote(str(Path(path).resolve())))
