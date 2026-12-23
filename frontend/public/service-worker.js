/* Service Worker FinLife: push-уведомления и быстрый запуск.
 *
 * Кэш (23.12.2026):
 * - файлы сборки /_next/static/* неизменяемы (в имени хэш) — отдаём из
 *   своего кэша, в сеть только за новыми. iOS чистит HTTP-кэш
 *   установленного приложения, CacheStorage живёт дольше — запуск не
 *   ждёт ~1 МБ скриптов;
 * - страницы (переходы) — сначала сеть. Если сеть молчит дольше
 *   NAV_TIMEOUT_MS или её нет — последняя сохранённая копия той же
 *   страницы. Страницы собираются заранее и данных пользователя не
 *   содержат: данные идут из /api и кэша react-query;
 * - /api, данные навигации Next (RSC), чужие адреса, не-GET — мимо кэша.
 *
 * Аварийно (что-то закэшировалось не так): поднять VERSION — при
 * активации старые кэши удаляются.
 */
var VERSION = 'v2';
var STATIC_CACHE = 'finlife-static-' + VERSION;
var PAGE_CACHE = 'finlife-pages-' + VERSION;
var NAV_TIMEOUT_MS = 2500;
var STATIC_MAX_ENTRIES = 300;   // файлы старых сборок со временем вытесняются

self.addEventListener('install', function() {
  self.skipWaiting();
});

self.addEventListener('activate', function(event) {
  event.waitUntil(
    caches.keys().then(function(keys) {
      return Promise.all(keys.map(function(key) {
        if (key.indexOf('finlife-') === 0 && key !== STATIC_CACHE && key !== PAGE_CACHE) {
          return caches.delete(key);
        }
        return null;
      }));
    }).then(function() {
      return self.clients.claim();
    })
  );
});

function trimCache(name, max) {
  return caches.open(name).then(function(cache) {
    return cache.keys().then(function(keys) {
      // keys() — в порядке добавления: удаляем самые старые
      if (keys.length <= max) return null;
      return Promise.all(keys.slice(0, keys.length - max).map(function(key) {
        return cache.delete(key);
      }));
    });
  });
}

function cacheFirst(event) {
  var request = event.request;
  event.respondWith(
    caches.open(STATIC_CACHE).then(function(cache) {
      return cache.match(request).then(function(hit) {
        if (hit) return hit;
        return fetch(request).then(function(response) {
          if (response.ok && response.type === 'basic') {
            var copy = response.clone();
            event.waitUntil(cache.put(request, copy).then(function() {
              return trimCache(STATIC_CACHE, STATIC_MAX_ENTRIES);
            }));
          }
          return response;
        });
      });
    })
  );
}

function cachedPage(request) {
  return caches.open(PAGE_CACHE).then(function(cache) {
    return cache.match(request);
  });
}

function networkFirst(event) {
  var request = event.request;
  event.respondWith(new Promise(function(resolve) {
    var settled = false;
    function finish(response) {
      if (settled || !response) return;
      settled = true;
      resolve(response);
    }

    // Сеть медлит — показываем сохранённую копию, если она есть; если нет,
    // ждём сеть дальше.
    var timer = setTimeout(function() {
      cachedPage(request).then(finish);
    }, NAV_TIMEOUT_MS);

    fetch(request).then(function(response) {
      clearTimeout(timer);
      // Перенаправления (например, на вход) не сохраняем
      if (response.ok && response.type === 'basic' && !response.redirected) {
        var copy = response.clone();
        event.waitUntil(caches.open(PAGE_CACHE).then(function(cache) {
          return cache.put(request, copy);
        }));
      }
      finish(response);
    }).catch(function() {
      clearTimeout(timer);
      cachedPage(request).then(function(hit) {
        finish(hit || Response.error());
      });
    });
  }));
}

self.addEventListener('fetch', function(event) {
  var request = event.request;
  if (request.method !== 'GET' || request.headers.has('range')) return;

  var url = new URL(request.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.indexOf('/api/') === 0) return;
  if (request.headers.get('RSC') || url.searchParams.has('_rsc')) return;

  if (url.pathname.indexOf('/_next/static/') === 0) {
    cacheFirst(event);
    return;
  }
  if (request.mode === 'navigate') {
    networkFirst(event);
  }
});

self.addEventListener('push', function(event) {
  if (!event.data) return;

  var data;
  try {
    data = event.data.json();
  } catch {
    data = { title: 'FinLife', body: event.data.text(), url: '/' };
  }

  event.waitUntil(
    self.registration.showNotification(data.title || 'FinLife', {
      body: data.body || '',
      icon: '/icon-192.png',
      badge: '/icon-192.png',
      data: { url: data.url || '/' }
    })
  );
});

self.addEventListener('notificationclick', function(event) {
  event.notification.close();
  var url = event.notification.data && event.notification.data.url ? event.notification.data.url : '/';
  event.waitUntil(
    clients.matchAll({ type: 'window', includeUncontrolled: true }).then(function(windowClients) {
      for (var i = 0; i < windowClients.length; i++) {
        var client = windowClients[i];
        if (client.url.indexOf(url) !== -1 && 'focus' in client) {
          return client.focus();
        }
      }
      return clients.openWindow(url);
    })
  );
});
