// Offline support for మన తెలుగు యాప్. Version 20261231094336
const CACHE='mana-telugu-20261231094336';
const CORE=['./','index.html','manifest.webmanifest','icon-192.png','icon-512.png','icon-maskable-512.png','apple-touch-icon.png','icon.svg'];
self.addEventListener('install',e=>{e.waitUntil(caches.open(CACHE).then(c=>c.addAll([...CORE,'news-sections.json'])).then(()=>self.skipWaiting()))});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k.startsWith('mana-telugu-')&&k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim()))});
const timeout=(p,ms)=>Promise.race([p,new Promise((_,r)=>setTimeout(()=>r(new Error('timeout')),ms))]);
async function freshPage(){ // fetch the newest page and store it; tell open windows if it changed
  const c=await caches.open(CACHE);const old=await c.match('index.html');
  const res=await fetch('index.html',{cache:'no-store'});if(!res.ok)throw new Error('bad');
  const body=await res.clone().text();await c.put('index.html',res.clone());await c.put('./',res.clone());
  if(old){const ob=await old.text();if(ob!==body){(await self.clients.matchAll()).forEach(w=>w.postMessage('updated'))}}
  return new Response(body,{headers:{'Content-Type':'text/html; charset=utf-8'}});
}
self.addEventListener('message',e=>{if(e.data==='refresh')e.waitUntil(freshPage().catch(()=>{}))});
self.addEventListener('fetch',e=>{
  const r=e.request;if(r.method!=='GET')return;const u=new URL(r.url);
  if(r.mode==='navigate'||(u.origin===location.origin&&/\/(index\.html)?$/.test(u.pathname))){
    // network first (fresh news when online), saved copy when offline or slow
    e.respondWith(timeout(freshPage(),6000).catch(async()=>(await caches.match('index.html'))||(await caches.match('./'))||Response.error()));return}
  if(u.origin===location.origin&&u.pathname.endsWith('/news-sections.json')){
    // news by topic: newest file when online, saved copy when offline or slow
    e.respondWith(timeout(fetch(r).then(res=>{if(!res.ok)throw new Error('bad');const cp=res.clone();caches.open(CACHE).then(c=>c.put('news-sections.json',cp));return res}),6000).catch(async()=>(await caches.match('news-sections.json'))||Response.error()));return}
  if(/fonts\.(googleapis|gstatic)\.com$/.test(u.hostname)){
    e.respondWith(caches.match(r).then(m=>m||fetch(r).then(res=>{const cp=res.clone();caches.open(CACHE).then(c=>c.put(r,cp));return res})).catch(()=>caches.match(r)));return}
  if(u.origin===location.origin){
    e.respondWith(caches.match(r).then(m=>{const net=fetch(r).then(res=>{if(res.ok){const cp=res.clone();caches.open(CACHE).then(c=>c.put(r,cp))}return res}).catch(()=>m);return m||net}));}
});
