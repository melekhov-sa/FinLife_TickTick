/* Service Worker FinLife: push-уведомления и быстрый запуск.
 *
 * Кэш:
 * - файлы сборки /_next/static/* неизменяемы (в имени хэш) — отдаём из
 *   своего кэша, в сеть только за новыми. iOS чистит HTTP-кэш
 *   установленного приложения, CacheStorage живёт дольше — запуск не
 *   ждёт ~1 МБ скриптов;
 * - страницы (переходы) — только из сети. Сохранённая копия — лишь когда
 *   сети нет совсем. Страницы данных пользователя не содержат: данные идут
 *   из /api и кэша react-query;
 * - /api, данные навигации Next (RSC), чужие адреса, не-GET — мимо кэша.
 *
 * Почему страницу не отдаём из кэша при медленной сети (так было до v3):
 * после деплоя копия ссылается на файлы прошлой сборки, которых на сервере
 * уже нет. 23.12 приложение из-за этого не открывалось ни в PWA, ни в
 * Safari: старая копия → файла нет → перезагрузка → снова старая копия.
 *
 * Аварийно (что-то закэшировалось не так): поднять VERSION — при
 * активации старые кэши удаляются.
 */
var VERSION = 'v3';
var STATIC_CACHE = 'finlife-static-' + VERSION;
var PAGE_CACHE = 'finlife-pages-' + VERSION;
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
  var network = fetch(request);

  // Свежую копию сохраняем в жизни события: waitUntil — сразу, пока
  // обработчик не закончился. Позже браузер его не примет и вправе
  // остановить service worker раньше, чем копия запишется.
  event.waitUntil(network.then(function(response) {
    // Перенаправления (например, на вход) не сохраняем
    if (!response.ok || response.type !== 'basic' || response.redirected) return null;
    var copy = response.clone();
    return caches.open(PAGE_CACHE).then(function(cache) {
      return cache.put(request, copy);
    });
  }).catch(function() {
    return null;
  }));

  event.respondWith(network.catch(function() {
    return cachedPage(request).then(function(hit) {
      return hit || Response.error();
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
