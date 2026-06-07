const DB_NAME = 'confluence-engine'
const DB_VERSION = 1
const STORE_NAME = 'overrides'

function openDB(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, DB_VERSION)
    request.onupgradeneeded = () => {
      request.result.createObjectStore(STORE_NAME)
    }
    request.onsuccess = () => resolve(request.result)
    request.onerror = () => reject(request.error)
  })
}

export async function loadOverrides(): Promise<Record<string, number>> {
  try {
    const db = await openDB()
    return new Promise((resolve) => {
      const tx = db.transaction(STORE_NAME, 'readonly')
      const store = tx.objectStore(STORE_NAME)
      const request = store.get('current')
      request.onsuccess = () => resolve(request.result ?? {})
      request.onerror = () => resolve({})
    })
  } catch {
    return {}
  }
}

export async function saveOverrides(overrides: Record<string, number>): Promise<void> {
  try {
    const db = await openDB()
    const tx = db.transaction(STORE_NAME, 'readwrite')
    tx.objectStore(STORE_NAME).put(overrides, 'current')
  } catch {
    // Silent fail — overrides will reset on refresh
  }
}
