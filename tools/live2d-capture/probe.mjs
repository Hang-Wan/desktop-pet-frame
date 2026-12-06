// 诊断：捕获页面到底卡在哪一步
import puppeteer from 'puppeteer-core'

const CHROME = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe'
const browser = await puppeteer.launch({
  executablePath: CHROME,
  headless: true,
  args: ['--no-sandbox', '--disable-gpu-sandbox', '--no-zygote', '--enable-unsafe-swiftshader'],
})
const page = await browser.newPage()
page.on('console', (m) => console.log('[console]', m.text()))
page.on('pageerror', (e) => console.log('[pageerror]', String(e).slice(0, 600)))
page.on('requestfailed', (r) => console.log('[reqfail]', r.url(), r.failure() && r.failure().errorText))
page.on('response', (r) => {
  if (r.status() >= 400) console.log('[http ' + r.status() + ']', r.url())
})
await page.goto('http://127.0.0.1:5299/capture.html', { waitUntil: 'domcontentloaded', timeout: 30000 })
await new Promise((r) => setTimeout(r, 15000))
const state = await page.evaluate(`({
  readyState: document.readyState,
  hasPIXI: typeof window.PIXI,
  pixiVersion: window.PIXI ? window.PIXI.VERSION : null,
  hasLive2d: typeof (window.PIXI && window.PIXI.live2d),
  hasCore: typeof window.Live2DCubismCore,
  cap: window.__cap ? { ready: window.__cap.ready, origW: window.__cap.origW, origH: window.__cap.origH } : null,
  capError: window.__capError,
  canvasCount: document.querySelectorAll('canvas').length,
})`)
console.log(JSON.stringify(state, null, 2))
await browser.close()