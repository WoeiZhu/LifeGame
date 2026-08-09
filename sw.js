// 離線快取：改版時把 CACHE 版本號 +1，舊快取會自動清掉
const CACHE = "lifegame-v1";
const ASSETS = [
  "./",
  "./index.html",
  "./support.js",
  "./manifest.webmanifest",
  "./data/game_data.js",
  "./vendor/react.production.min.js",
  "./vendor/react-dom.production.min.js",
  "./vendor/manrope-latin.woff2",
  "./icons/icon-192.png",
  "./icons/icon-512.png",
];
for (const g of ["boy", "girl"]) {
  for (let i = 1; i <= 7; i++) {
    ASSETS.push("./assets/partners/partner_" + g + "_0" + i + ".webp");
  }
}

self.addEventListener("install", (e) => {
  e.waitUntil(
    caches.open(CACHE)
      // 單一檔案失敗不讓整個安裝掛掉
      .then((c) => Promise.all(ASSETS.map((u) => c.add(u).catch(() => {}))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys()
      .then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

// cache-first：離線可玩；有網路時順手把新檔案補進快取
self.addEventListener("fetch", (e) => {
  if (e.request.method !== "GET") return;
  e.respondWith(
    caches.match(e.request).then((hit) =>
      hit ||
      fetch(e.request).then((res) => {
        if (res.ok && new URL(e.request.url).origin === location.origin) {
          const copy = res.clone();
          caches.open(CACHE).then((c) => c.put(e.request, copy));
        }
        return res;
      }).catch(() => caches.match("./index.html"))
    )
  );
});