self.addEventListener('install', event => {
  event.waitUntil(caches.open('aarogya-shell-v1').then(cache => cache.addAll(['/', '/favicon.svg'])))
  self.skipWaiting()
})

self.addEventListener('activate', event => {
  event.waitUntil(self.clients.claim())
})

self.addEventListener('fetch', event => {
  const req = event.request
  if (req.method !== 'GET') return
  event.respondWith(
    fetch(req).then(res => {
      const copy = res.clone()
      caches.open('aarogya-runtime-v1').then(cache => cache.put(req, copy)).catch(() => {})
      return res
    }).catch(() => caches.match(req).then(cached => cached || caches.match('/')))
  )
})
