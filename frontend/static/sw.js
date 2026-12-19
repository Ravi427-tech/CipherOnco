// CareAI Oncology Platform - PWA Service Worker
const CACHE_NAME = 'careai-v1';
const ASSETS_TO_CACHE = [
  '/',
  '/app/static/manifest.json'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      return cache.addAll(ASSETS_TO_CACHE).catch(() => {});
    })
  );
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) => {
      return Promise.all(
        keys.map((key) => {
          if (key !== CACHE_NAME) {
            return caches.delete(key);
          }
        })
      );
    })
  );
  self.clients.claim();
});

self.addEventListener('fetch', (event) => {
  // Let network handle dynamic API and Streamlit WebSocket traffic
  event.respondWith(
    fetch(event.request).catch(() => caches.match(event.request))
  );
});
