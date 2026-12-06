// Live2D 鲸鱼娘逐帧捕获驱动 v2：动作(motion) + 表情(expression) 两类任务
// 用法：node capture.mjs [任务名...]   （不带参数 = 全部任务）
import puppeteer from 'puppeteer-core'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const OUT = path.join(HERE, 'frames')
const CHROME =
  process.env.CHROME_PATH || 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe'
const URL_ = 'http://127.0.0.1:5299/cap/capture.html'
const FPS = 24
const WARMUP_FRAMES = 36 // 1.5s 预热：物理沉降 + 眨眼进入自然状态
const FADE = 0.4 // 表情淡入/淡出秒数

const MANIFEST = JSON.parse(
  fs.readFileSync(path.resolve(HERE, '../../assets/live2d-src/assets/model/manifest.json'), 'utf8')
)

// kind: motion = 播动作文件; expr = 基础姿势 + 表情（weight 渐变）
const ALL_JOBS = [
  // ---- 动作类（已捕获过，保留可重跑）----
  { name: 'base_idle', kind: 'motion', src: null, dur: 6.0, tail: 0, loop: true },
  { name: 'bubble', kind: 'motion', src: 'bubble', dur: 5.0, tail: 0.6, loop: false },
  { name: 'stretch', kind: 'motion', src: 'aidale', dur: 4.77, tail: 0.6, loop: false },
  { name: 'catpaw', kind: 'motion', src: 'idle', dur: 4.0, tail: 0.4, loop: false },
  { name: 'ketchup', kind: 'motion', src: 'ketchup', dur: 5.0, tail: 0.6, loop: false },
  { name: 'openlid', kind: 'motion', src: 'openLid', dur: 1.0, tail: 0.5, loop: false },
  { name: 'selfie', kind: 'motion', src: 'selfie', dur: 3.3, tail: 0.6, loop: false },
  { name: 'selfie_quick', kind: 'motion', src: 'selfieQuick', dur: 1.27, tail: 0.4, loop: false },
  { name: 'splash', kind: 'motion', src: 'splash', dur: 0.47, tail: 0.5, loop: false },
  // ---- 表情类（二期新增）----
  { name: 'angry', kind: 'expr', src: '生气', dur: 2.2, tail: 0.5, loop: false },
  { name: 'shy', kind: 'expr', src: '脸红', dur: 2.2, tail: 0.5, loop: false },
  { name: 'drag', kind: 'expr', src: '晕晕', dur: 2.2, tail: 0.5, loop: false },
  { name: 'think', kind: 'expr', src: '问号', dur: 2.2, tail: 0.5, loop: false },
  { name: 'sleep', kind: 'expr', src: '闭眼口水', dur: 4.5, tail: 0, loop: true },
  { name: 'sleepy', kind: 'expr', src: '呆呆眼', dur: 2.2, tail: 0.5, loop: false },
  { name: 'tea', kind: 'expr', src: '巴菲', dur: 2.2, tail: 0.5, loop: false },
]

const only = process.argv.slice(2).filter((a) => !a.startsWith('--'))
const JOBS = only.length ? ALL_JOBS.filter((j) => only.includes(j.name)) : ALL_JOBS

const browser = await puppeteer.launch({
  executablePath: CHROME,
  headless: true,
  args: [
    '--no-sandbox',
    '--disable-gpu-sandbox',
    '--no-zygote',
    '--disable-dev-shm-usage',
    '--enable-unsafe-swiftshader',
    '--window-size=600,600',
  ],
})
const page = await browser.newPage()
await page.setViewport({ width: 560, height: 560, deviceScaleFactor: 1 })
page.on('pageerror', (e) => console.log('  [pageerror]', String(e).slice(0, 300)))

const DT = 1000 / FPS
for (const job of JOBS) {
  const { name, kind, src, dur, tail, loop } = job
  console.log(`▶ ${name}  ${kind}=${src ?? '(基础姿势)'}  ${dur}s +${tail}s${loop ? ' [循环]' : ''}`)
  const t0 = Date.now()
  await page.goto(URL_, { waitUntil: 'domcontentloaded' })
  await page.waitForFunction('window.__cap && (window.__cap.ready === true || window.__capError)', {
    timeout: 90000,
  })
  const err = await page.evaluate('window.__capError')
  if (err) {
    console.log('  ✗ 加载失败:', err)
    continue
  }

  const dir = path.join(OUT, name)
  fs.rmSync(dir, { recursive: true, force: true })
  fs.mkdirSync(dir, { recursive: true })

  // 预热（不保存）
  await page.evaluate(`(async () => { for (let i = 0; i < ${WARMUP_FRAMES}; i++) __cap.step(${DT}); })()`)

  let paramsJson = 'null'
  if (kind === 'motion') {
    await page.evaluate(`__cap.playMotion('${src}')`)
  } else {
    const meta = MANIFEST.expressions[src]
    if (!meta) {
      console.log('  ✗ manifest 里没有这个表情:', src)
      continue
    }
    paramsJson = JSON.stringify(meta.params)
    await page.evaluate(`__cap.setExpression(${paramsJson})`)
    console.log(`  表情参数 ${meta.params.length} 个`)
  }

  const total = Math.round((dur + tail) * FPS)
  const spanSec = dur + tail
  for (let f = 0; f < total; f++) {
    let wArg = ''
    if (kind === 'expr') {
      const t = f / FPS
      let w = 1
      if (t < FADE) w = t / FADE
      else if (!loop && t > spanSec - FADE) w = Math.max(0, (spanSec - t) / FADE)
      wArg = `, ${w.toFixed(4)}`
    }
    const dataUrl = await page.evaluate(`__cap.step(${DT}${wArg})`)
    const b64 = dataUrl.slice(dataUrl.indexOf(',') + 1)
    fs.writeFileSync(path.join(dir, `f${String(f).padStart(3, '0')}.png`), Buffer.from(b64, 'base64'))
  }
  console.log(`  ✓ ${total} 帧 / ${((Date.now() - t0) / 1000).toFixed(1)}s`)
}
await browser.close()
console.log('DONE')