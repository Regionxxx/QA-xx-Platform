import http from 'node:http'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'

const DIST = path.resolve(process.env.V3_DIST || path.join(os.tmpdir(), 'qa-v3-demo', 'dist'))
const PORT = 5173
const API_HOST = '127.0.0.1'
const API_PORT = 8000
const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.gif': 'image/gif',
  '.ico': 'image/x-icon',
  '.woff': 'font/woff',
  '.woff2': 'font/woff2',
  '.ttf': 'font/ttf',
  '.map': 'application/json',
}

function proxy(req, res) {
  const options = {
    hostname: API_HOST,
    port: API_PORT,
    path: req.url,
    method: req.method,
    headers: { ...req.headers, host: API_HOST + ':' + API_PORT },
  }
  const proxyReq = http.request(options, (proxyRes) => {
    res.writeHead(proxyRes.statusCode || 502, proxyRes.headers)
    proxyRes.pipe(res)
  })
  proxyReq.on('error', (err) => {
    res.writeHead(502, { 'Content-Type': 'application/json; charset=utf-8' })
    res.end(JSON.stringify({ code: 500, message: 'backend unavailable: ' + err.message, data: null }))
  })
  req.pipe(proxyReq)
}

const server = http.createServer((req, res) => {
  const url = req.url || '/'
  if (url.startsWith('/api/') || url === '/health' || url.startsWith('/docs') || url.startsWith('/openapi.json')) {
    return proxy(req, res)
  }
  let pathname = decodeURIComponent(url.split('?')[0])
  if (pathname === '/') pathname = '/index.html'
  let filePath = path.join(DIST, pathname)
  if (filePath !== DIST && !filePath.startsWith(DIST + path.sep)) {
    res.writeHead(403)
    res.end('forbidden')
    return
  }
  fs.stat(filePath, (err, stat) => {
    if (err || !stat.isFile()) {
      if (path.extname(pathname)) {
        res.writeHead(404)
        res.end('not found')
        return
      }
      filePath = path.join(DIST, 'index.html')
    }
    fs.readFile(filePath, (readErr, data) => {
      if (readErr) {
        res.writeHead(404)
        res.end('not found')
        return
      }
      res.writeHead(200, {
        'Content-Type': MIME[path.extname(filePath)] || 'application/octet-stream',
        'Cache-Control': 'no-store',
      })
      res.end(data)
    })
  })
})
server.listen(PORT, '127.0.0.1', () => {
  console.log('V3 frontend static server listening at http://127.0.0.1:' + PORT + ' (proxying /api -> 127.0.0.1:8000)')
})