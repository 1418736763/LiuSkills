import {protect} from './guard.mjs'
import {recover} from './recovery.mjs'
import {accounts,identity,ensureAccount,eligibility} from './account.mjs'
import {plan,journal,submitOnce} from './submit.mjs'
import {monitor} from './monitor.mjs'
import {rmdir} from 'node:fs/promises'
import {tmpdir} from 'node:os'
import {join} from 'node:path'

export async function run(o) {
  const {token,competition:key,phase,files,rounds,accountFile,withPage,metadata}=o
  const jobs=await plan(files,rounds)
  const store=await journal(token,key,jobs,o.resume)
  const {state}=store
  const mot=['MOT17','MOT20'].includes(key)
  let cleared=false,calls=0
  const report=o.report||(()=>{})
  try{
    report({inputs:files.length,planned:jobs.length})
    if(!mot&&!o.readScore)throw Error('需要比赛专用取分函数')
    for(const pass of ['accept','score'])for(const job of jobs){
      const old=state.items[job.id]
      if(old?.done || (pass==='accept'&&old?.id))continue
      if(!old&&jobs.some(j=>j.name===job.name&&state.items[j.id]?.phase==='unknown'))continue
      await recover(async()=>withPage(async p=>{
        const g=await protect(p,key)
        const list=await accounts(accountFile)
        const current=await identity(g,p,key,list)
        const prior=state.items[job.id]
        const candidates=o.select?o.select(list):list
        const eligible=a=>!state.accounts[a.key]&&!a.line.includes(key+' 总额度已满')
        const target=prior?list.find(a=>a.key===prior.account):candidates.find(eligible)
        if(!target)throw Error('无可用的授权账号')
        await ensureAccount(g,p,key,list,current,target)
        await g.go(key)
        const step=fn=>g.step(key,fn)
        const read=()=>step(()=>p.evaluate(name=>[...document.querySelectorAll('tr')].map(r=>[...r.cells].slice(0,5).map(c=>c.innerText.trim())).filter(c=>c[1]===name),job.name))
        const info=await eligibility(g,p,key,phase)
        if(!prior){
          if(info.reason){
            state.accounts[target.key]=info.reason
            await store.save()
            if(info.reason==='total'&&key==='DanceTrack')await o.markFull(target.key)
            report({unavailable:info.reason})
            return
          }
          const meta=await metadata(job)
          const fresh=(await accounts(accountFile)).find(a=>a.key===target.key)
          if(!fresh||!eligible(fresh))throw Error('账号状态改变')
          await step(()=>p.snapshot())
          await step(()=>p.fill('input[name=name]',meta.method))
          await step(()=>p.fill('input[name=speed]',String(meta.speed)))
          const before=[...new Set((await read()).map(c=>c[0]))]
          await submitOnce(store,job,{account:target.key,before,total:info.total},async path=>{
            await step(()=>{calls++;return p.setInputFiles('input[name=data_file]',[path])})
          })
        }
        const scoreFor=mot?row=>/^\d+(\.\d+)?$/.test(row.score)?row.score:null:row=>o.readScore({g,p,key,row,job})
        const result=await monitor(store,job,read,ms=>g.wait(ms),scoreFor,pass==='accept')
        const ids=new Set((await read()).filter(r=>!result.before.includes(r[0])).map(r=>r[0]))
        const now=await step(()=>p.evaluate(()=>Number([...document.body.innerText.matchAll(/(\d+)\s+out of/g)][1]?.[1])))
        report({pass,calls,distinct:ids.size,delta:now-result.total,phase:result.phase,score:result.score})
      }))
      if(!state.items[job.id])return {status:'unavailable',calls}
    }
    const results=jobs.map(j=>{const r=state.items[j.id];return {status:r?.phase||'pending',score:r?.score}})
    if(jobs.every(j=>state.items[j.id]?.done)){await store.clear();cleared=true}
    return {results,calls,complete:cleared}
  }finally{
    await store.release()
    if(cleared)await rmdir(join(tmpdir(),'cb-task-'+token))
  }
}
