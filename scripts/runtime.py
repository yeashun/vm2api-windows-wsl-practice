"""Build version-checked read-only overrides; never copy a real deployment's data."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

def proxy_url(config):
    host=config['proxy_host']
    if host=='auto':
        host=subprocess.check_output(['ip','-4','route','show','default'],text=True).split()[2]
    return 'http://'+host+':'+str(config['proxy_port'])

def patch_web(dist):
    dist=Path(dist)
    html=(dist/'index.html').read_text(encoding='utf-8')
    entry_name=re.search(r'/assets/(index-[A-Za-z0-9_-]+\.js)',html).group(1)
    entry=(dist/'assets'/entry_name).read_text(encoding='utf-8')
    overview_names=set(re.findall(r'overview-[A-Za-z0-9_-]+\.js',entry))
    matches=[]
    original='let e=r(j()),t=r(re()),n=ie(`1h`),a=r(i(n))'
    for name in overview_names:
        data=(dist/'assets'/name).read_text(encoding='utf-8')
        if original in data:matches.append((name,data))
    if len(matches)!=1:raise ValueError('Overview bundle differs from tested v1.4.225; refusing to guess')
    name,data=matches[0]
    assert data.count(original)==1
    data=data.replace(original,'let e=r(j(1e4)),t=r(re(1e4)),n=ie(`1h`),a=r(i(n,1e4))')
    new='overview-practice-'+hashlib.sha256(data.encode()).hexdigest()[:12]+'.js'
    (dist/'assets'/new).write_text(data,encoding='utf-8')
    entry=entry.replace(name,new)
    role_labels='admin:`管理员`,super:`运维`,user:`租户`'
    matches=[]
    for name in set(re.findall(r'users-[A-Za-z0-9_-]+\.js',entry)):
        data=(dist/'assets'/name).read_text(encoding='utf-8')
        if role_labels in data:matches.append((name,data))
    if len(matches)!=1:raise ValueError('Users bundle differs from tested version')
    name,data=matches[0]
    data=data.replace(role_labels,role_labels+',viewer:`只读`')
    new='users-practice-'+hashlib.sha256(data.encode()).hexdigest()[:12]+'.js'
    (dist/'assets'/new).write_text(data,encoding='utf-8')
    entry=entry.replace(name,new)
    new_entry='index-practice-'+hashlib.sha256(entry.encode()).hexdigest()[:12]+'.js'
    (dist/'assets'/new_entry).write_text(entry,encoding='utf-8')
    (dist/'index.html').write_text(html.replace(entry_name,new_entry),encoding='utf-8')
    return dict(entry=new_entry,overview_interval_seconds=10,viewer_label=True)

def prepare(runtime):
    runtime=Path(runtime).resolve()
    if not (runtime/'.practice-owned').is_file():raise ValueError('Missing ownership marker')
    tree=runtime/'.upstream'
    lock=json.loads((Path(__file__).resolve().parents[1]/'upstream.lock.json').read_text())
    image=lock['image']
    dist=runtime/'web-dist'
    # Never overwrite files bind-mounted into a running gateway.
    config=json.loads((runtime/'practice.json').read_text())
    running=subprocess.run(['docker','inspect','--format','{{.State.Running}}',config['project_name']],capture_output=True,text=True)
    if running.returncode==0 and running.stdout.strip()=='true':
        raise ValueError('Installation is running; stop only this practice gateway before rebuilding overrides')
    dist.mkdir(exist_ok=True)
    container=subprocess.check_output(['docker','create',image],text=True).strip()
    try:subprocess.run(['docker','cp',container+':/opt/vm2api/web/dist/.',str(dist)],check=True)
    finally:subprocess.run(['docker','rm',container],check=True,stdout=subprocess.DEVNULL)
    bundle=patch_web(dist)
    mounts=[('./pg_dump','/usr/local/bin/pg_dump'),('./pg_restore','/usr/local/bin/pg_restore'),('./web-dist','/opt/vm2api/web/dist')]
    for name in lock['backend_overrides']:
        source=tree/name
        if not source.is_file():raise ValueError('Patched source missing: '+name)
        mounts.append(('./.upstream/'+name,'/opt/vm2api/'+name))
    compose='services:\n  vm2api:\n    environment:\n      HOST: 127.0.0.1\n    volumes:\n'
    compose+=''.join('      - '+json.dumps(source+':'+target+':ro')+'\n' for source,target in mounts)
    (runtime/'compose.practice.yml').write_text(compose,encoding='utf-8')
    (runtime/'practice-build.json').write_text(json.dumps(bundle,indent=2)+'\n')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['proxy','prepare','patch-web'])
    parser.add_argument('path')
    args=parser.parse_args()
    if args.action=='proxy':print(proxy_url(json.loads(Path(args.path).read_text())))
    elif args.action=='patch-web':print(json.dumps(patch_web(args.path)))
    else:prepare(args.path)
