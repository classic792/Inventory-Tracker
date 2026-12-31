import { createPairing } from './pairing.mjs'
import { X509Certificate } from 'node:crypto'
import { createServer } from 'node:https'
import { networkInterfaces } from 'node:os'
import { execFileSync } from 'node:child_process'
import { readFileSync } from 'node:fs'
import QRCode from 'qrcode'

export default function scanner() {
  return {
    name: 'phone-scanner',
    configureServer(vite) {
      let active, tls, address
      function stop() {
        if (!active) return
        clearTimeout(active.timer)
        active.server.close()
        active.phone = null
        active.photo = null
        const server = active.server
        setTimeout(() => server.closeAllConnections(), 500).unref()
        active = null
      }
      vite.httpServer?.once('close', stop)
      vite.middlewares.use('/phone-pair', async (req,res) => {
        const reply = (code,body='',type='application/json') => {res.writeHead(code,{'Content-Type':type,'Cache-Control':'no-store'}); res.end(body)}
        if (!['::1','127.0.0.1','::ffff:127.0.0.1'].includes(req.socket.remoteAddress) ||
            !/^(localhost|127\.0\.0\.1|\[::1\]):\d+$/.test(req.headers.host) ||
            req.headers.origin !== 'http://' + req.headers.host || req.method !== 'POST') return reply(403)
        const id = req.headers['x-scan-id']
        const owner = req.headers['x-scanner-owner']
        if (!owner || owner.length < 32) return reply(403)
        const scan = { id, label:req.headers['x-label-photo'] === 'yes' }
        if (req.url === '/start' && !id) return reply(400)
        if (active) {
          if (owner !== active.owner) return reply(409,'Another laptop tab is paired. Disconnect it first.')
          return active.desktop(req.url, scan, reply)
        }
        if (req.url !== '/start') return reply(410)
        const interfaces = networkInterfaces()
        const ip = [...(interfaces['Wi-Fi'] || []),...Object.values(interfaces).flat()]
          .find(x => x.family === 'IPv4' && /^(192\.168|10|172\.(1[6-9]|2\d|3[01]))\./.test(x.address))?.address
        if (!ip) return reply(503,'Connect the laptop to Wi-Fi first.')
        try {
          if (address !== ip) {
            tls = JSON.parse(execFileSync('../backend/venv/Scripts/python.exe',['scanner/cert.py',ip]))
            address = ip
          }
          const session = createPairing(owner,scan,() => {
            if (active === session) stop()
          })
          const server = createServer(tls,(request,response) => {
            function send(status,body='',type='text/plain') {
              response.writeHead(status,{'Content-Type':type+'; charset=utf-8','Cache-Control':'no-store'})
              response.end(body)
            }
            if (request.url === '/' && request.method === 'GET') return send(200,readFileSync('scanner/phone.html'),'text/html')
            if (session !== active) return send(410)
            session.mobile(request,send)
          })
          session.server = server
          active = session
          await new Promise((resolve,reject) => server.once('error',reject).listen(8443,ip,resolve))
          const url = 'https://'+ip+':8443/'
          const qr = await QRCode.toDataURL(url+'#'+session.invite,{width:280})
          reply(200,JSON.stringify({qr,url,fingerprint:new X509Certificate(tls.cert).fingerprint256}))
        } catch (err) {
          vite.config.logger.error(err.message)
          stop()
          reply(503,'Could not start phone scanner. Check port 8443 and the backend virtual environment.')
        }
      })
    },
  }
}
