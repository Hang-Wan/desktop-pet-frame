// 表情 rig 决定性探针：同会话 A/B 帧差（隔 1-2 帧，漂移≈0）+ 参数读回
import puppeteer from 'puppeteer-core'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const OUT = path.join(HERE, 'probe_out')
const CHROME = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe'
const URL_ = 'http://127.0.0.1:5299/cap/capture.html'
const FPS = 24
const DT = 1000 / FPS

const MANIFEST = JSON.parse(
  fs.readFileSync(path.resolve(HERE, '../../assets/live2d-src/assets/model/manifest.json'), 'utf8')
)
const CANDIDATES = ['魔爪', '魔爪换色', '晕晕', '吐魂', '情绪花花', '感叹号', '阴暗', '闭眼口水', '生气', '脸红']

fs.mkdirSync(OUT, { recursive: true })
const browser = await puppeteer.launch({
  executablePath: CHROME,
  headless: true,
  args: ['--no-sandbox', '--disable-gpu-sandbox', '--no-zygote', '--enable-unsafe-swiftshader'],
})
const page = await browser.newPage()
await page.setViewport({ width: 560, height: 560 })

for (const expr of CANDIDATES) {
  const meta = MANIFEST.expressions[expr]
  if (!meta) { console.log(expr, ': manifest 缺失'); continue }
  await page.goto(URL_, { waitUntil: 'domcontentloaded' })
  await page.waitForFunction('window.__cap && (window.__cap.ready === true || window.__capError)', { timeout: 60000 })
  const err = await page.evaluate('window.__capError')
  if (err) { console.log(expr, ': 加载失败', err); continue }

  await page.evaluate(`(async()=>{for(let i=0;i<36;i++)__cap.step(${DT})})()`)
  await page.evaluate(`__cap.setExpression(${JSON.stringify(meta.params)})`)
  const ids = meta.params.map((p) => p.id)
  // A 帧：权重 0（纯基础姿势）
  const a = await page.evaluate(`(()=>{let d=null;for(let i=0;i<39;i++)d=__cap.step(${DT},0);return d})()`)
  const before = await page.evaluate(`(${JSON.stringify(ids)}).map(id=>__cap.param(id))`)
  // B 帧：权重 1
  const b = await page.evaluate(`(()=>{let d=null;for(let i=0;i<2;i++)d=__cap.step(${DT},1);return d})()`)
  const after = await page.evaluate(`(${JSON.stringify(ids)}).map(id=>__cap.param(id))`)

  const safe = expr.replace(/[^\w\u4e00-\u9fff]/g, '_')
  fs.writeFileSync(path.join(OUT, `${safe}_A.png`), Buffer.from(a.slice(a.indexOf(',') + 1), 'base64'))
  fs.writeFileSync(path.join(OUT, `${safe}_B.png`), Buffer.from(b.slice(b.indexOf(',') + 1), 'base64'))
  const deltas = ids.map((id, i) => `${id}:${before[i]?.toFixed?.(2)}→${after[i]?.toFixed?.(2)}`)
  console.log(`${expr}  参数变化: ${deltas.join('  ')}`)
}
await browser.close()
console.log('PROBE_DONE')