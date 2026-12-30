import { urls, check, afterAuth } from './allowlist.mjs'
import { Transient } from './recovery.mjs'

const sleep = ms => new Promise(resolve => setTimeout(resolve, ms))
const competitions = ['DanceTrack', 'SportsMOT', 'MOT17', 'MOT20']
const binding = '__cbBlockedRoute'

// Install before site scripts. CDP also records same-document changes that
// cannot be canceled, including changes reverted in the same JS turn.
const init = `(() => {
  if (window !== top) return
  const initial = location.href
  const report = window.${binding}
  window.navigation?.addEventListener('navigate', e => {
    if (e.destination.sameDocument && e.destination.url !== initial) {
      if (e.cancelable) e.preventDefault()
      report('route')
    }
  }, true)
  window.open = () => { report('popup'); return null }
  document.addEventListener('click', e => {
    const a = e.target.closest?.('a[target]')
    if (a && a.target && a.target !== '_self') {
      e.preventDefault()
      report('popup')
    }
  }, true)
})()`

export async function protect(page, competition) {
  const blank = await page.url()
  if (!competitions.includes(competition) || !['about:blank','chrome://new-tab-page/','chrome://newtab/'].includes(blank))
    throw Error('需要新空白页和指定比赛')
  const send = (method, params = {}) => page.cdp(method, params)
  await send('Page.enable')
  await send('Runtime.enable')
  await send('Runtime.addBinding', { name: binding })
  await send('Page.addScriptToEvaluateOnNewDocument', { source: init })
  await send('Network.setBypassServiceWorker', { bypass: true })
  const root = (await send('Page.getFrameTree')).frameTree.frame.id
  if (!root) throw Error('无法识别主框架')
  await send('Fetch.enable', { patterns: [{ resourceType: 'Document', requestStage: 'Request' }] })

  let stopped = false, current = blank
  async function fail(requestId) {
    stopped = true
    if (requestId) await send('Fetch.failRequest', { requestId, errorReason: 'Aborted' })
    throw Error('白名单拦截，终止本轮')
  }
  async function safe(fn) {
    if (stopped) throw Error('本轮已终止')
    try { return await fn() } catch (e) { stopped = true; throw e }
  }
  async function pump(plan) {
    for (const {method, params: e} of await page.events()) {
      if (method === 'Fetch.requestPaused') {
        const {requestId, request, frameId, redirectedRequestId} = e
        if (!frameId) return fail(requestId)
        // Embedded resources are site-managed. Never operate their frames.
        if (frameId === root) {
          const target = request.url + (request.urlFragment || '')
          const first = plan && !plan.sent && !redirectedRequestId &&
            target === plan.target && request.method === plan.method
          const home = plan?.auth && plan.sent && !plan.home &&
            redirectedRequestId === plan.id && request.method === 'GET' && target === urls.home
          if (!first && !home) return fail(requestId)
          plan.sent = true
          plan.id = requestId
          plan.home = Boolean(home)
          plan.expected = target
        }
        await send('Fetch.continueRequest', {requestId})
      }
      if ((method === 'Runtime.bindingCalled' && e.name === binding) ||
          method === 'Page.windowOpen' ||
          (method === 'Page.navigatedWithinDocument' && e.frameId === root &&
           e.url !== (plan?.expected || current))) return fail()
      if (method === 'Page.frameNavigated' && !e.frame.parentId) {
        const u = e.frame.url + (e.frame.urlFragment || '')
        if (e.frame.id !== root || u !== (plan?.expected || current)) return fail()
        if (plan?.sent) plan.committed = true
      }
      if (method === 'Page.loadEventFired' && plan?.committed) plan.loaded = true
    }
  }
  async function verify() {
    await pump()
    if (await page.url() !== current) return fail()
  }
  async function navigate(key, selector) {
    return safe(async () => {
      await verify()
      const auth = selector !== undefined
      if (auth) {
        if (!['login','logout'].includes(key) || !selector ||
            (key === 'login' ? current !== urls.login : ![urls.profile, urls[competition]].includes(current)))
          return fail()
      } else if (!['login','profile',competition].includes(key)) return fail()
      const target = check(urls[key], key)
      if (!auth && target === current) return
      const plan = {target, auth, method: auth ? 'POST' : 'GET'}
      // A synchronous goto would hold the browser lock while Fetch is paused.
      const expression = auth ? `(() => {
        const nodes = document.querySelectorAll(${JSON.stringify(selector)})
        const el = nodes[0]
        if (nodes.length !== 1 || (el.href || el.form?.action || el.action) !== ${JSON.stringify(target)})
          throw Error('unexpected form')
        setTimeout(() => el.click(), 0)
      })()` : `setTimeout(() => location.assign(${JSON.stringify(target)}), 0)`
      const r = await send('Runtime.evaluate', {expression})
      if (r.exceptionDetails) return fail()
      const limit = Date.now() + 30000
      while (!plan.loaded) {
        if (Date.now() > limit) {
          await pump(plan)
          const actual = await page.url()
          if (actual !== current && actual !== plan.expected) return fail()
          if (!plan.loaded) throw new Transient('导航超时，重建后核对状态')
        }
        await sleep(25)
        await pump(plan)
      }
      current = await page.url()
      if (current !== plan.expected) return fail()
      if (auth) afterAuth(current, key)
      else check(current, key)
      await verify()
      return current === urls.home ? 'redirect-only' : key
    })
  }
  return Object.freeze({
    go: key => navigate(key),
    auth: (key, selector) => navigate(key, selector ?? ''),
    step: (key, action) => safe(async () => {
      await verify()
      if (!['login', 'profile', competition].includes(key)) return fail()
      check(current, key)
      const result = await action()
      await verify()
      return result
    }),
    wait: ms => safe(async () => {
      const end = Date.now() + ms
      do { await verify(); await sleep(100) } while (Date.now() < end)
      await verify()
    })
  })
}
