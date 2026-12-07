const C="karting-v2",CORE=["./","index.html","manifest.json","apple-touch-icon.png","icon-192.png","icon-512.png"];
self.addEventListener("install",e=>{e.waitUntil(caches.open(C).then(c=>c.addAll(CORE)));self.skipWaiting()});
self.addEventListener("activate",e=>e.waitUntil(self.clients.claim()));
self.addEventListener("fetch",e=>{
  const u=new URL(e.request.url);
  if(e.request.method!=="GET")return;
  // red primero (datos y página), y si no hay cobertura, lo último guardado
  e.respondWith(fetch(e.request).then(r=>{
    if(u.origin===location.origin){const cp=r.clone();const key=u.pathname.endsWith("data.json")?new Request("data.json"):e.request;caches.open(C).then(c=>c.put(key,cp))}
    else if(u.hostname.includes("open-meteo")){const cp=r.clone();caches.open(C).then(c=>c.put("wx",cp))}
    return r}).catch(()=>caches.match(u.pathname.endsWith("data.json")?"data.json":u.hostname.includes("open-meteo")?"wx":e.request).then(r=>r||caches.match("index.html"))));
});
