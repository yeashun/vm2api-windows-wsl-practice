"""Provision only the explicitly configured practice users and slot."""
import argparse
import json
import re
import secrets
from practice import PRIVATE, config, panel, save

parser=argparse.ArgumentParser()
parser.add_argument('--viewers',action='store_true')
args=parser.parse_args()
cfg=config()
names=cfg['client_names']
assert len(set(names))==len(names)
assert all(re.fullmatch(r'[A-Za-z][A-Za-z0-9._-]{1,31}',name) for name in names)
slot=cfg['slot_id']
assert any(row['id']==slot for row in panel('/api/panel/vms')['data']['items']), 'Create and authorize the configured slot first'
manifest_path=PRIVATE/'clients.json'
saved=json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
keys=panel('/api/panel/api-keys')['keys']
for name in names:
    existing=[row for row in keys if row['name']==name]
    if existing and (name not in saved or existing[0]['id']!=saved[name]['id']):
        raise RuntimeError('Unmanaged same-name Key exists; refusing to change it: '+name)
    if len(existing)>1:raise RuntimeError('Duplicate Key name: '+name)
lan_path=PRIVATE/'lan.json'
base=(json.loads(lan_path.read_text(encoding='utf-8-sig'))['ApiBase'] if lan_path.exists()
      else 'http://127.0.0.1:'+str(cfg['port'])+'/v1')
policy=dict(max_concurrency=cfg['key_concurrency'],rpm=cfg['key_rpm'],quota=0,quota_requests=0,
            rate_limit_5h=0,rate_limit_1d=0,rate_limit_7d=0,expires_at=None)
client_dir=PRIVATE/'clients'
client_dir.mkdir(exist_ok=True)
for name in names:
    if name in saved:
        item=next(row for row in keys if row['id']==saved[name]['id'])
        key=panel('/api/panel/api-keys/'+item['id']+'/reveal','POST',{})['key']
    else:
        item=panel('/api/panel/api-keys','POST',dict(name=name,category='oauth',group_type='openai',allowed_vms=[slot],**policy))['item']
        key=item['key']
        saved[name]=dict(id=item['id'])
        save(manifest_path,saved)
    panel('/api/panel/api-keys/'+item['id'],'PATCH',policy)
    (client_dir/(name+'.env')).write_text('OPENAI_BASE_URL='+base+'\nOPENAI_API_KEY='+key+'\nOPENAI_MODEL='+cfg['model']+'\n',encoding='utf-8')
    quota=panel('/v1/me/quota',key=key)
    assert quota['concurrency']['limit']==cfg['key_concurrency'] and quota['rpm']['limit']==cfg['key_rpm']
panel('/api/panel/vms/'+slot,'PATCH',dict(max_concurrency=cfg['slot_concurrency'],max_rpm=cfg['slot_rpm']))
panel('/api/panel/backups/config','PUT',dict(enabled=True,interval_hours=24,retention=7))
if args.viewers:
    users={row['username']:row for row in panel('/api/panel/users')['data']['items']}
    path=PRIVATE/'viewer-passwords.json'
    passwords=json.loads(path.read_text()) if path.exists() else {}
    for name in names:
        if name in users and (users[name]['role']!='viewer' or name not in passwords):
            raise RuntimeError('Unmanaged same-name panel user exists; no password reset performed: '+name)
    folder=PRIVATE/'viewers'
    folder.mkdir(exist_ok=True)
    url=base.removesuffix('/v1')+'/console/#/overview'
    for name in names:
        if name not in users:
            passwords.setdefault(name,secrets.token_urlsafe(18))
            save(path,passwords)
            panel('/api/panel/users','POST',dict(username=name,password=passwords[name],role='viewer',vm_create_quota=0,concurrency=0))
        (folder/(name+'.txt')).write_text('URL: '+url+'\nUsername: '+name+'\nPassword: '+passwords[name]+'\n',encoding='utf-8')
print(json.dumps(dict(clients=names,viewer_accounts=args.viewers,credentials_directory=str(PRIVATE)),ensure_ascii=False))
