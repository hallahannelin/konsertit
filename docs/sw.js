// Service worker: makes the page installable, works offline, and shows push reminders.
const CACHE = "konsertit-v1";
const SHELL = ["./", "index.html", "manifest.json", "icon-192.png", "icon-512.png"];

self.addEventListener("install", e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys()
    .then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

// Network first (fresh list), fall back to the cached copy when offline.
self.addEventListener("fetch", e => {
  if (e.request.method !== "GET" || new URL(e.request.url).origin !== location.origin) return;
  e.respondWith(
    fetch(e.request).then(res => {
      const copy = res.clone();
      const key = e.request.url.split("?")[0];
      caches.open(CACHE).then(c => c.put(key, copy));
      return res;
    }).catch(() => caches.match(e.request.url.split("?")[0]).then(r => r || caches.match("./")))
  );
});

self.addEventListener("push", e => {
  let data = { title: "Konsertit 🎵", body: "Katso tulevat konsertit!" };
  try { data = { ...data, ...e.data.json() }; } catch (_) {}
  e.waitUntil(self.registration.showNotification(data.title, {
    body: data.body, icon: "icon-192.png", badge: "icon-192.png", tag: "konsertit",
  }));
});

self.addEventListener("notificationclick", e => {
  e.notification.close();
  e.waitUntil(clients.matchAll({ type: "window", includeUncontrolled: true }).then(list => {
    for (const c of list) if ("focus" in c) return c.navigate(self.registration.scope).then(w => w && w.focus());
    return clients.openWindow(self.registration.scope);
  }));
});
