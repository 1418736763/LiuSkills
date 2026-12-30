// Optional adapter for a caller-provided Playwright Chromium BrowserContext.
// The runner owns navigation. Only guard.mjs may release paused requests.
const events = [
  'Fetch.requestPaused', 'Runtime.bindingCalled', 'Page.windowOpen',
  'Page.navigatedWithinDocument', 'Page.frameNavigated', 'Page.loadEventFired'
]

export function withBrowserContext(context) {
  if (typeof context?.newPage !== 'function' || typeof context.newCDPSession !== 'function')
    throw Error('浏览器上下文缺少专用页或 CDP 支持')
  return async fn => {
    const page = await context.newPage()
    try {
      const session = await context.newCDPSession(page)
      const queue = []
      for (const method of events)
        session.on(method, params => queue.push({method, params}))
      const adapter = {
        url: () => page.url(),
        cdp: (method, params) => session.send(method, params),
        events: () => queue.splice(0),
        evaluate: (...args) => page.evaluate(...args),
        snapshot: () => page.locator('body').ariaSnapshot(),
        click: (...args) => page.click(...args),
        fill: (...args) => page.fill(...args),
        setInputFiles: (...args) => page.setInputFiles(...args),
        waitForEvent: (...args) => page.waitForEvent(...args)
      }
      return await fn(adapter)
    } finally {
      // Closing the target also closes its CDP session. Keep Fetch active until then.
      await page.close()
    }
  }
}
