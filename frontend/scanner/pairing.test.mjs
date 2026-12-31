import { test } from 'node:test'
import assert from 'node:assert/strict'
import { EventEmitter } from 'node:events'
import { createPairing } from './pairing.mjs'

function setup(t) {
  t.mock.timers.enable({apis:['setTimeout']})
  let closed = false
  const state = createPairing('owner',{id:'a',label:false},() => { closed = true })
  function desktop(action,id='a') {
    let result
    state.desktop('/'+action,{id,label:true},(code,body) => { result = {code,body} })
    return result
  }
  const invite = state.invite
  function mobile(action,token,id='a') {
    const request = new EventEmitter()
    request.url = '/'+action
    request.method = action === 'scan' && !id ? 'GET' : 'POST'
    request.headers = {authorization:'Bearer '+token,'content-type':'image/jpeg','x-scan-id':id}
    let result
    state.mobile(request,(code,body) => { result = {code,body} })
    request.emit('data',Buffer.from([255,216,255,217]))
    request.emit('end')
    return result
  }
  const phone = JSON.parse(mobile('claim',invite).body).token
  return { desktop, mobile, invite, phone, closed:()=>closed }
}

test('one QR claim, approval, two scans and mobile disconnect',t => {
  const {desktop,mobile,invite,phone,closed} = setup(t)
  assert.equal(mobile('claim',invite).code,403)
  assert.equal(mobile('scan',phone).code,409)
  assert.equal(JSON.parse(mobile('scan',phone,null).body).pin,JSON.parse(desktop('poll').body).pin)
  desktop('approve')
  assert.equal(mobile('scan',invite).code,403)
  assert.equal(mobile('scan',phone).code,204)
  assert.equal(mobile('scan',phone).code,409)
  assert.ok(Buffer.isBuffer(desktop('poll').body))
  assert.equal(desktop('start','b').code,200)
  assert.equal(JSON.parse(mobile('scan',phone,null).body).scan.label,true)
  assert.equal(mobile('scan',phone,'a').code,409)
  assert.equal(mobile('scan',phone,'b').code,204)
  assert.equal(desktop('poll','a').code,410)
  assert.ok(Buffer.isBuffer(desktop('poll','b').body))
  mobile('disconnect',phone)
  assert.ok(closed())
})

test('cancel drops photo, preserves pairing, laptop can disconnect',t => {
  const {desktop,mobile,phone,closed} = setup(t)
  desktop('approve')
  mobile('scan',phone)
  desktop('cancel')
  assert.equal(desktop('start','b').code,200)
  assert.equal(JSON.parse(desktop('poll','b').body).approved,true)
  desktop('disconnect')
  assert.ok(closed())
})

test('polls do not extend ten minute timeout, uploads do',t => {
  const {desktop,mobile,phone,closed} = setup(t)
  desktop('approve')
  t.mock.timers.tick(590000)
  mobile('scan',phone)
  t.mock.timers.tick(599999)
  mobile('scan',phone,null)
  desktop('status')
  assert.equal(closed(),false)
  t.mock.timers.tick(1)
  assert.ok(closed())
})

test('unapproved pairing expires after two minutes',t => {
  const {closed} = setup(t)
  t.mock.timers.tick(120000)
  assert.ok(closed())
})
