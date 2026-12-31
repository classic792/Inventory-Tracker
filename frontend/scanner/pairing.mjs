import { randomBytes, randomInt } from 'node:crypto'

const token = () => randomBytes(32).toString('hex')

export function createPairing(owner, scan, close) {
  const state = { owner, scan, invite:token(), approved:false, photo:null }
  function expire(ms = 600000) {
    clearTimeout(state.timer)
    state.timer = setTimeout(close,ms)
  }
  expire(120000)

  state.desktop = (path, target, reply) => {
    const status = () => reply(200,JSON.stringify({
      approved:state.approved, device:state.device, pin:state.pin,
      online:Date.now()-state.lastSeen < 12000,
    }))
    if (path === '/disconnect') { close(); return reply(204) }
    if (path === '/status') return status()
    if (path === '/start') {
      if (!state.approved || state.scan) return reply(409,'Close the current phone scan first.')
      state.scan = target
      expire()
      return status()
    }
    if (!state.scan || target.id !== state.scan.id) return reply(410)
    if (path === '/cancel') {
      if (!state.approved) close()
      state.scan = state.photo = null
      return reply(204)
    }
    if (path === '/approve') {
      if (!state.phone || state.approved) return reply(409)
      state.approved = true
      state.pin = undefined
      expire()
      return status()
    }
    if (path !== '/poll') return reply(404)
    if (!state.photo) return status()
    const photo = state.photo
    state.scan = state.photo = null
    return reply(200,photo,'image/jpeg')
  }

  state.mobile = (req,send) => {
    const auth = req.headers.authorization
    if (req.url === '/claim' && req.method === 'POST' && state.invite && auth === 'Bearer '+state.invite) {
      state.invite = null
      state.phone = token()
      state.pin = String(randomInt(100000,1000000))
      state.device = /iPhone/i.test(req.headers['user-agent']) ? 'iPhone' : 'Mobile browser'
      state.lastSeen = Date.now()
      return send(200,JSON.stringify({token:state.phone}))
    }
    if (!state.phone || auth !== 'Bearer '+state.phone) return send(403)
    state.lastSeen = Date.now()
    if (req.url === '/disconnect' && req.method === 'POST') {
      send(204)
      close()
      return
    }
    if (req.url !== '/scan') return send(404)
    if (req.method === 'GET') return send(200,JSON.stringify({
      pin:state.pin, scan:state.approved && !state.photo ? state.scan : null,
    }))
    const current = state.scan
    if (!state.approved || !current || state.photo || current.id !== req.headers['x-scan-id']) return send(409)
    if (req.method !== 'POST' || req.headers['content-type'] !== 'image/jpeg') return send(400)
    const chunks = []
    let size = 0
    req.on('data',chunk => {
      size += chunk.length
      if (size > 5242880) return req.destroy()
      chunks.push(chunk)
    })
    req.on('end',() => {
      if (state.scan !== current || state.photo || !state.phone) return send(409)
      const data = Buffer.concat(chunks)
      if (data[0] !== 255 || data[1] !== 216 || data.at(-2) !== 255 || data.at(-1) !== 217) return send(400)
      state.photo = data
      expire()
      send(204)
    })
  }
  return state
}
