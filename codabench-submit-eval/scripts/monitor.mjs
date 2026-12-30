import { Transient } from './recovery.mjs'

export function match(rows, name, record) {
  const ids = new Map()
  for (const [id,file,,status,score] of rows) {
    if (!id || file!==name || (record.id ? id!==record.id : record.before.includes(id))) continue
    if (!ids.has(id) || (status==='Finished' && score)) ids.set(id,{id,status,score})
  }
  if (ids.size>1) throw Error('接收编号不唯一，只核查，不重传')
  return ids.values().next().value
}
export async function monitor(store,job,read,wait,scoreFor,acceptedOnly=false) {
  const r=store.state.items[job.id]
  if (r.done) return r
  for (let i=0;i<12;i++) {
    const row=match(await read(),job.name,r)
    if (row) {
      r.id=row.id
      r.phase=row.status
      if (/^(Failed|Cancelled|Canceled|Error)$/i.test(row.status)) r.done=true
      if (row.status==='Finished') {
        const score=await scoreFor(row)
        if (score!=null && score!=='') {r.score=score;r.done=true}
      }
      await store.save()
      if (r.done || acceptedOnly) return r
    }
    await wait(i<4?1500:4000)
  }
  if (!r.id) throw new Transient('接收待核对，禁止重传')
  return r
}
