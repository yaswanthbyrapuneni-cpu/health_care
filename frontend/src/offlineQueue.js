const DB_NAME = 'aarogya_offline'
const STORE = 'sync_queue'
const VERSION = 1

function openDb() {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB_NAME, VERSION)
    req.onupgradeneeded = () => req.result.createObjectStore(STORE, { keyPath: 'client_event_id' })
    req.onsuccess = () => resolve(req.result)
    req.onerror = () => reject(req.error)
  })
}

export async function queueEvent(event) {
  const db = await openDb()
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, 'readwrite')
    tx.objectStore(STORE).put(event)
    tx.oncomplete = resolve
    tx.onerror = () => reject(tx.error)
  })
}

export async function listQueuedEvents() {
  const db = await openDb()
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, 'readonly')
    const req = tx.objectStore(STORE).getAll()
    req.onsuccess = () => resolve(req.result)
    req.onerror = () => reject(req.error)
  })
}

export async function removeQueuedEvents(ids) {
  const db = await openDb()
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, 'readwrite')
    ids.forEach(id => tx.objectStore(STORE).delete(id))
    tx.oncomplete = resolve
    tx.onerror = () => reject(tx.error)
  })
}
