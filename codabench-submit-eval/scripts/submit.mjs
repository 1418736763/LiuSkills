import { realpath, readFile, writeFile, mkdir, unlink, rename } from 'node:fs/promises'
import { basename, join } from 'node:path'
import { createHash, randomUUID } from 'node:crypto'
import { tmpdir } from 'node:os'

export const digest = s => createHash('sha256').update(s).digest('hex')
export async function plan(files, rounds = 1) {
  if (!Number.isSafeInteger(rounds) || rounds < 1 || !files.length) throw Error('清单或轮次无效')
  const unique = new Map()
  for (const file of files) {
    const path = await realpath(file)
    const key = process.platform === 'win32' ? path.toLowerCase() : path
    if (!unique.has(key)) unique.set(key, path)
  }
  const jobs = []
  for (const [key, path] of unique) for (let round=1; round<=rounds; round++) {
    jobs.push({id:digest(JSON.stringify([key,round])),path,name:basename(path),round})
  }
  return jobs
}

// Reuse the same task token on recovery. Never put credentials in this directory.
export async function journal(token, competition, jobs, resume=false) {
  if (!/^[a-f0-9-]{32,64}$/.test(token)) throw Error('任务标识无效')
  const dir = join(tmpdir(),'cb-task-'+token)
  const manifest = JSON.stringify([competition,jobs.map(j=>j.id)])
  const file = join(dir,'state.json')
  const lock = join(dir,'active')
  if (!resume) {
    await mkdir(dir,{mode:0o700})
    await writeFile(file, JSON.stringify({manifest,items:{},accounts:{}}),{flag:'wx',mode:0o600})
  }
  const state = JSON.parse(await readFile(file,'utf8'))
  if (state.manifest!==manifest || !state.items || !state.accounts) throw Error('任务清单不匹配')
  await writeFile(lock,String(process.pid),{flag:'wx'})
  const save = async () => {
    const temp = join(dir,randomUUID())
    await writeFile(temp,JSON.stringify(state),{flag:'wx',mode:0o600,flush:true})
    await rename(temp,file)
  }
  return {state,save,release:()=>unlink(lock),async clear(){
    if (!jobs.every(j=>state.items[j.id]?.done)) throw Error('未完成，保留现场')
    await unlink(file)
  }}
}
export async function submitOnce(store,job,context,upload) {
  if (store.state.items[job.id]) return false
  store.state.items[job.id]={...context,phase:'unknown'}
  await store.save()
  await upload(job.path)
  return true
}
