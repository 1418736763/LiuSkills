import assert from 'node:assert/strict'
import {plan,journal,submitOnce} from './submit.mjs'
import {match,monitor} from './monitor.mjs'
import {recover,Transient} from './recovery.mjs'
import {randomUUID} from 'node:crypto'
import {rmdir} from 'node:fs/promises'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {fileURLToPath} from 'node:url'
const file=fileURLToPath(new URL('./runner.mjs',import.meta.url)),token=randomUUID(),jobs=await plan([file,file])
assert.equal(jobs.length,1)
assert.equal((await plan([file,file],2)).length,2)
assert.equal((await plan([file,fileURLToPath(import.meta.url)])).length,2)
const j=jobs[0],open=resume=>journal(token,'MOT17',jobs,resume)
let s=await open(false),n=0
await assert.rejects(open(true))
await assert.rejects(submitOnce(s,j,{before:['old']},async()=>{n++;throw Error('lost')}))
await s.release()
s=await open(true)
assert.equal(await submitOnce(s,j,{},async()=>n++),false)
assert.equal(n,1)
const row=['new',j.name,'','Finished','64.6']
assert.throws(()=>match([row,['x',j.name]],j.name,s.state.items[j.id]))
const r=await monitor(s,j,async()=>[['old',j.name],row,row],async()=>{},a=>a.score)
assert.equal(r.score,'64.6')
assert.equal(r.id,'new')
assert.equal(match([['old',j.name]],j.name,{before:['old']}),undefined)
assert.equal(match([['new',j.name,'','Running',''],row],j.name,r).score,'64.6')
await s.clear();await s.release();await rmdir(join(tmpdir(),'cb-task-'+token))
let k=0
await recover(()=>{if(!k++)throw new Transient('timeout')},async()=>{})
assert.equal(k,2)
await assert.rejects(recover(()=>{k++;throw Error('guard')},async()=>{}))
assert.equal(k,3)
console.log('PASS')
