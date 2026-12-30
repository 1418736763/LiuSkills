import {readFile} from 'node:fs/promises'
import {digest} from './submit.mjs'
import {Transient} from './recovery.mjs'

export async function accounts(path) {
  const lines=(await readFile(path,'utf8')).split(/\r?\n/).map(s=>s.trim())
  const password=lines.find(s=>s.startsWith('密码都为：'))?.slice('密码都为：'.length).trim()
  return lines.filter(s=>/^\S+@\S+/.test(s)).map(line=>{
    const user=line.split(/\s/)[0]
    return {key:digest(user.toLowerCase()),user,password,line}
  })
}
export async function identity(g,p,competition,list) {
  await g.go(competition)
  await g.wait(1100)
  const logged=await g.step(competition,()=>p.evaluate(()=>document.querySelector('a[href="/accounts/logout/"]')?'yes':document.querySelector('a[href="/accounts/login/"]')?'no':''))
  if (!logged) throw new Transient('登录状态未就绪')
  if (logged==='no') return null
  await g.go('profile')
  const words=await g.step('profile',()=>p.evaluate(()=>document.body.innerText.toLowerCase().split(/\s+/)))
  const matched=list.filter(a=>words.includes(a.user.toLowerCase()))
  if (matched.length!==1) throw Error('账号无法唯一匹配')
  return matched[0]
}
export async function ensureAccount(g,p,competition,list,current,target) {
  if(current?.key===target.key) return
  if(!target.password) throw Error('需要人工登录')
  if(current){
    await g.step('profile',()=>p.snapshot())
    await g.step('profile',()=>p.click('.user-menu-button'))
    await g.step('profile',()=>p.snapshot())
    await g.auth('logout','.user-menu a[href="/accounts/logout/"]')
  }
  await g.go('login')
  await g.step('login',()=>p.snapshot())
  const btn=await g.step('login',()=>p.evaluate(()=>document.querySelector('input[name=password]')?.form.querySelector('button[type=submit],input[type=submit],button:not([type])')?.tagName))
  if(!btn) throw Error('登录表单未确认')
  await g.step('login',()=>p.fill('input[name=username]',target.user))
  await g.step('login',()=>p.fill('input[name=password]',target.password))
  const status=await g.auth('login',btn==='BUTTON'?'form:has(input[name=password]) button':'form:has(input[name=password]) input[type=submit]')
  if(status!=='redirect-only') throw Error('登录未成功，暂停自动登录')
  const actual=await identity(g,p,competition,list)
  if(actual?.key!==target.key) throw Error('登录身份不符')
}
export async function eligibility(g,p,key,phase) {
  for(let i=0;i<25;i++){
    await g.wait(650)
    const s=await g.step(key,()=>p.evaluate(phase=>{
      const text=document.body.innerText
      const m=text.match(/Registration Status:\s*(Denied|Pending|Rejected|Not Registered)/i)
      if(m)return {reason:m[1]}
      if(!text.includes(phase))return null
      const counts=[...text.matchAll(/(\d+)\s+out of\s+(\d+|∞)/g)].map(m=>[Number(m[1]),m[2]==='∞'?Infinity:Number(m[2])])
      const loaded=[...document.querySelectorAll('table')].some(t=>t.innerText.includes('File name')&&t.innerText.includes('.zip'))
      if(counts.length<2||(!loaded&&counts[1][0]!==0))return null
      const full=counts[1][0]>=counts[1][1]?'total':counts[0][0]>=counts[0][1]?'daily':''
      if(!full&&!document.querySelector('input[type=file]:enabled'))return null
      return {reason:full,total:counts[1][0]}
    },phase))
    if(s)return s
  }
  throw new Transient('提交页未就绪')
}
