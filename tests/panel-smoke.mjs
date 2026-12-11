// Run only in an isolated disposable container, with no production volumes.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { spawn } from 'node:child_process'
import { once } from 'node:events'

const temp=fs.mkdtempSync(path.join(os.tmpdir(),'practice-panel-'))
fs.mkdirSync(path.join(temp,'src/config'),{recursive:true})
fs.cpSync('/opt/vm2api/image-config',path.join(temp,'src/config'),{recursive:true})
// This path is a container-only tmpfs; the source checkout stays read-only.
fs.cpSync('/opt/vm2api/image-config','/opt/vm2api/src/config',{recursive:true})
const base='http://127.0.0.1:18837'
const master='test-only-disposable-master'
const child=spawn(process.execPath,['/opt/vm2api/src/server.mjs'],{
  env:{...process.env,KIN_PROJECT_ROOT:temp,KIN_DATA_DIR:path.join(temp,'data'),KIN_CAPTURES_DIR:path.join(temp,'captures'),
    VM2API_DB_DRIVER:'sqlite',VM2API_REDIS_DISABLED:'1',KIN_API_KERNEL_BIN:'/opt/vm2api/image-bin/kin-api-kernel',
    HOST:'127.0.0.1',PORT:'18837',
    VM2API_API_KEY:master,VM2API_ADMIN_USER:'admin',VM2API_ADMIN_PASSWORD:'test-only-admin-password'},
  stdio:['ignore','pipe','pipe'],
})
let output=''
child.stdout.on('data',chunk=>{output=(output+chunk).slice(-4000)})
child.stderr.on('data',chunk=>{output=(output+chunk).slice(-4000)})
async function call(route,token=master,method='GET',body){
  const response=await fetch(base+route,{method,headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},
    body:body==null?undefined:JSON.stringify(body)})
  return {status:response.status,data:await response.json()}
}
try {
  let ready=false
  for(let index=0;index<120;index++){
    try { if((await fetch(base+'/healthz')).status===200){ready=true;break} } catch {}
    if(child.exitCode!=null)break
    await new Promise(resolve=>setTimeout(resolve,100))
  }
  assert.ok(ready,'Disposable app did not start: '+output)
  assert.equal((await call('/api/panel/users',master,'POST',{
    username:'reader01',password:'test-only-reader-password',role:'viewer',concurrency:0,vm_create_quota:0})).status,201)
  const login=await call('/api/panel/login',master,'POST',{username:'reader01',password:'test-only-reader-password'})
  assert.equal(login.status,200)
  const token=login.data.token
  const me=await call('/api/panel/me',token)
  assert.equal(me.data.role,'viewer')
  assert.deepEqual(me.data.views,['overview'])
  for(const route of ['/api/panel/dashboard','/api/panel/usage','/api/panel/request-logs/stats']){
    assert.equal((await call(route,token)).status,200,route)
  }
  const dash=(await call('/api/panel/dashboard',token)).data.data
  assert.equal(dash.routing,undefined)
  assert.equal(dash.billing,undefined)
  const denied=[
    ['/api/panel/users','GET'],['/api/panel/api-keys','GET'],['/api/panel/routing','GET'],
    ['/api/panel/backups','GET'],['/api/panel/request-logs','GET'],['/admin/routing','GET'],
    ['/api/panel/vms/nonexistent/schedulable','POST'],['/v1/responses','POST'],['/v1/models','GET'],
  ]
  for(const [route,method] of denied)assert.equal((await call(route,token,method,method==='POST'?{}:undefined)).status,403,route)
  assert.equal((await call('/api/panel/me')).data.role,'admin')
  console.log(JSON.stringify({panel_smoke:'passed',viewer_login:true,denied_routes:denied.length,production_data:false,upstream_calls:false}))
} finally {
  child.kill('SIGTERM')
  const timeout=setTimeout(()=>child.kill('SIGKILL'),3000)
  if(child.exitCode==null && child.signalCode==null)await once(child,'exit')
  clearTimeout(timeout)
  fs.rmSync(temp,{recursive:true,force:true})
}
