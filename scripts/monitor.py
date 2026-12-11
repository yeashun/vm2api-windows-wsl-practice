"""Local checks and weekly verified backups. No credentials or prompts in stdout."""
import argparse
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import tarfile
import tempfile
import time
import urllib.request
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode
from practice import PRIVATE, ROOT, config, env, linux, linux_path, panel, save

def sha(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def recent_summary(rows):
    errors=[row for row in rows if int(row.get('status') or 0)>=400]
    counts={}
    for row in errors:
        code=row.get('error_code') or 'unknown'
        counts[code]=counts.get(code,0)+1
    return dict(requests=len(rows),errors=len(errors),error_codes=counts,
                error_rate=len(errors)/len(rows) if rows else None)

def export_backup(cfg):
    subprocess.run(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',str(ROOT/'scripts/Protect-Backup.ps1')],
                   check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    folder=Path(cfg['backup_directory']).resolve()
    folder.mkdir(parents=True,exist_ok=True)
    record=panel('/api/panel/backups','POST',{},timeout=240)['item']
    if record.get('status')!='ok':raise RuntimeError('Panel backup failed')
    name='vm2api-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'.zip'
    final=folder/name
    pending=final.with_suffix('.zip.partial')
    with tempfile.TemporaryDirectory(prefix='.practice-export-',dir=folder) as tmp:
        stage=Path(tmp)
        snapshot=stage/'panel-backup.tar.gz'
        request=urllib.request.Request('http://127.0.0.1:'+str(cfg['port'])+'/api/panel/backups/'+record['id']+'/download',
            headers={'Authorization':'Bearer '+env()['VM2API_API_KEY']})
        http=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with http.open(request,timeout=180) as response,snapshot.open('wb') as output:
            expected=response.headers.get('x-kin-backup-sha256')
            shutil.copyfileobj(response,output)
        if not expected or sha(snapshot)!=expected or expected!=record['sha256']:raise RuntimeError('Snapshot checksum mismatch')
        with tarfile.open(snapshot) as archive:
            manifest=json.load(archive.extractfile('./manifest.json'))
            for member,digest in manifest['sha256s'].items():
                stream=archive.extractfile('./'+member)
                if hashlib.file_digest(stream,'sha256').hexdigest()!=digest:raise RuntimeError('Snapshot member mismatch')
        runtime=stage/'runtime.tar.gz'
        linux('umask 077; tar -czf '+shlex.quote(linux_path(runtime))+" --exclude='vms/*/run' -C "+shlex.quote(cfg['runtime_root'])+
            ' .env docker-compose.yml compose.practice.yml practice.json .practice-owned .upstream web-dist pg_dump pg_restore src/config vms bin share',timeout=240)
        entries={'panel-backup.tar.gz':snapshot,'runtime.tar.gz':runtime}
        for path in PRIVATE.rglob('*'):
            if path.is_file() and path.name not in ('monitor.lock',) and path.suffix not in ('.log',):
                entries['windows-private/'+path.relative_to(PRIVATE).as_posix()]=path
        checksums={member:sha(path) for member,path in entries.items()}
        with zipfile.ZipFile(pending,'w',zipfile.ZIP_DEFLATED) as archive:
            for member,path in entries.items():archive.write(path,member)
            archive.writestr('manifest.json',json.dumps(dict(sha256=checksums,contains_credentials=True)))
        with zipfile.ZipFile(pending) as archive:
            if archive.testzip() is not None:raise RuntimeError('ZIP CRC failed')
            for member,digest in checksums.items():
                with archive.open(member) as stream:
                    if hashlib.file_digest(stream,'sha256').hexdigest()!=digest:raise RuntimeError('ZIP member checksum failed')
        pending.replace(final)
    result=dict(file=str(final),sha256=sha(final),verified=True,created_at=datetime.now(timezone.utc).isoformat())
    save(folder/'latest.json',result)
    for old in sorted(folder.glob('vm2api-????????T??????Z.zip'),reverse=True)[4:]:
        if old.resolve().parent==folder and not old.is_symlink():old.unlink()
    return result

def run(force_backup=False):
    cfg=config()
    status=dict(checked_at=datetime.now(timezone.utc).isoformat(),gateway=False,alerts=[])
    state_path=PRIVATE/'monitor-state.json'
    state=json.loads(state_path.read_text()) if state_path.exists() else {}
    try:
        panel('/api/panel/me',timeout=8)
        status['gateway']=True
    except Exception:
        subprocess.run(['powershell.exe','-NoProfile','-WindowStyle','Hidden','-ExecutionPolicy','Bypass','-File',str(ROOT/'scripts/Start.ps1')],
            timeout=180,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        try:panel('/api/panel/me',timeout=8);status['gateway']=True
        except Exception:status['alerts'].append('gateway_unavailable')
    if status['gateway']:
        try:
            data=panel('/api/panel/vms/'+cfg['slot_id']+'/openai-quota/refresh','POST',{},timeout=45).get('data',{})
            if data.get('ok') is False:raise RuntimeError('Upstream quota refresh failed')
            status['quota_windows']=data.get('windows',[])
            for window in status['quota_windows']:
                if isinstance(window.get('used_percent'),(int,float)) and window['used_percent']>=80:
                    status['alerts'].append('quota_'+window['id']+('_critical' if window['used_percent']>=95 else '_warning'))
        except Exception:status['alerts'].append('quota_check_failed')
        try:
            since=(datetime.now(timezone.utc)-timedelta(minutes=15)).isoformat().replace('+00:00','Z')
            rows=[]
            for offset in range(0,1500,300):
                page=panel('/api/panel/request-logs?'+urlencode(dict(since=since,limit=300,offset=offset,include_muted=1)))
                rows+=page['items']
                if len(rows)>=page['total']:break
            status['recent_calls']=recent_summary(rows)
            if len(rows)>=5 and status['recent_calls']['error_rate']>=.2:status['alerts'].append('recent_call_failures')
        except Exception:status['alerts'].append('request_log_check_failed')
        try:
            if force_backup or time.time()-state.get('last_export',0)>=7*86400:
                status['backup']=export_backup(cfg)
                state['last_export']=time.time()
        except Exception:status['alerts'].append('backup_export_failed')
    save(state_path,state)
    save(PRIVATE/'status.json',status)
    print(json.dumps(status,ensure_ascii=False))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--backup',action='store_true')
    args=parser.parse_args()
    PRIVATE.mkdir(exist_ok=True)
    if os.name!='nt':raise SystemExit('Run monitor.py using Windows Python; WSL is managed through wsl.exe')
    import msvcrt
    with (PRIVATE/'monitor.lock').open('a+b') as lock:
        lock.seek(0)
        try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:raise SystemExit(0)
        try:run(args.backup)
        finally:lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1)
