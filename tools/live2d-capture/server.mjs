// 静态服务器：把 live2d-src/assets 喂给捕获页面（模型/贴图/vendor 脚本）
import http from 'node:http'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const ROOT = path.resolve(HERE, '../../assets/live2d-src/assets')
const PORT = Number(process.argv[2]) || 5299

const MIME = {
  '.js': 'application/javascript; charset=utf-8',
  '.mjs': 'application/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.png': 'image/png',
  '.html': 'text/html; charset=utf-8',
  '.moc3': 'application/octet-stream',
}

http
  .createServer((req, res) => {
    const u = decodeURIComponent((req.url || '/').split('?')[0])
    let file, base
    if (u.startsWith('/cap/')) {
      base = HERE // 捕获工具目录（capture.html 等）
      file = path.normalize(path.join(HERE, u.slice(4)))
    } else {
      base = ROOT // 素材目录（vendor/model/...）
      file = path.normalize(path.join(ROOT, u))
    }
    if (!file.startsWith(base)) {
      res.writeHead(403)
      return res.end('forbidden')
    }
    fs.readFile(file, (err, buf) => {
      if (err) {
        res.writeHead(404)
        return res.end('not found: ' + u)
      }
      const ext = path.extname(file).toLowerCase()
      res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream', 'Cache-Control': 'no-store' })
      res.end(buf)
    })
  })
  .listen(PORT, '127.0.0.1', () => console.log(`[cap-server] serving ${ROOT} at http://127.0.0.1:${PORT}`))