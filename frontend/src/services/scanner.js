let owner
export const hasScanner = () => Boolean(owner)

export function scannerRequest(path, id, label = false) {
  owner ??= crypto.randomUUID()
  return fetch('/phone-pair/' + path, {
    method:'POST', keepalive:path === 'disconnect' || path === 'cancel',
    headers:{'X-Scanner-Owner':owner, 'X-Scan-Id':id || '', 'X-Label-Photo':label ? 'yes' : 'no'},
  })
}

export function disconnectScanner() {
  if (!owner) return
  scannerRequest('disconnect').catch(() => {})
  owner = undefined
  window.dispatchEvent(new Event('scanner:off'))
}

if (import.meta.env.DEV) {
  window.addEventListener('pagehide',disconnectScanner)
  window.addEventListener('auth:unauthorized',disconnectScanner)
}
