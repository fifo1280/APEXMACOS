/* Tlačítko „Celá obrazovka“ pro telefon/tablet (skryje lištu prohlížeče). */
(function () {
  var d = document, de = d.documentElement;
  [['apple-mobile-web-app-capable', 'yes'], ['mobile-web-app-capable', 'yes'], ['apple-mobile-web-app-status-bar-style', 'black-translucent']].forEach(function (m) {
    var e = d.createElement('meta'); e.name = m[0]; e.content = m[1]; d.head.appendChild(e);
  });
  var can = !!(de.requestFullscreen || de.webkitRequestFullscreen);
  var isFs = function () { return !!(d.fullscreenElement || d.webkitFullscreenElement); };
  var b = d.createElement('button');
  b.id = 'fsBtn'; b.type = 'button'; b.setAttribute('aria-label', 'Celá obrazovka');
  b.style.cssText = 'position:fixed;right:10px;bottom:10px;z-index:99999;width:48px;height:48px;border-radius:12px;border:1px solid rgba(255,255,255,.45);' +
    'background:rgba(20,20,20,.62);color:#fff;font:26px/46px sans-serif;text-align:center;padding:0;cursor:pointer;opacity:.85;touch-action:manipulation';
  b.textContent = '⛶';
  var timer;
  function wake() { b.style.display = isFs() ? 'none' : 'block'; if (!isFs()) { b.style.opacity = '.85'; clearTimeout(timer); timer = setTimeout(function () { b.style.opacity = '.25'; }, 4000); } }
  function hint() {
    var h = d.createElement('div');
    h.style.cssText = 'position:fixed;inset:0;z-index:100000;background:rgba(0,0,0,.85);color:#fff;font:18px/1.5 sans-serif;display:flex;align-items:center;justify-content:center;padding:28px;text-align:center';
    h.textContent = 'Tento prohlížeč celou obrazovku nepodporuje. Na iPhonu/iPadu: Sdílet → „Přidat na plochu“ a spusť z plochy (bez lišty). Dotykem zavřeš.';
    h.onclick = function () { h.remove(); }; d.body.appendChild(h);
  }
  b.onclick = function (ev) {
    ev.stopPropagation();
    if (!can) return hint();
    var r = (de.requestFullscreen || de.webkitRequestFullscreen).call(de);
    if (r && r.catch) r.catch(hint);
  };
  ['fullscreenchange', 'webkitfullscreenchange'].forEach(function (n) { d.addEventListener(n, wake); });
  d.addEventListener('pointerdown', function () { if (!isFs()) wake(); }, true);

  /* Displej nezhasíná: Wake Lock (jen HTTPS/localhost), v prostém http záloha přes skryté smyčkové video (jako NoSleep.js). */
  var lock = null, vid = null, started = false;
  var MP4 = 'data:video/mp4;base64,AAAAIGZ0eXBpc29tAAACAGlzb21pc28yYXZjMW1wNDEAAANzbW9vdgAAAGxtdmhkAAAAAAAAAAAAAAAAAAAD6AAAA+gAAQAAAQAAAAAAAAAAAAAAAAEAAAAAAAAAAAAAAAAAAAABAAAAAAAAAAAAAAAAAABAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAgAAAp10cmFrAAAAXHRraGQAAAADAAAAAAAAAAAAAAABAAAAAAAAA+gAAAAAAAAAAAAAAAAAAAAAAAEAAAAAAAAAAAAAAAAAAAABAAAAAAAAAAAAAAAAAABAAAAAABAAAAAQAAAAAAAkZWR0cwAAABxlbHN0AAAAAAAAAAEAAAPoAAAQAAABAAAAAAIVbWRpYQAAACBtZGhkAAAAAAAAAAAAAAAAAAAoAAAAKABVxAAAAAAALWhkbHIAAAAAAAAAAHZpZGUAAAAAAAAAAAAAAABWaWRlb0hhbmRsZXIAAAABwG1pbmYAAAAUdm1oZAAAAAEAAAAAAAAAAAAAACRkaW5mAAAAHGRyZWYAAAAAAAAAAQAAAAx1cmwgAAAAAQAAAYBzdGJsAAAAvHN0c2QAAAAAAAAAAQAAAKxhdmMxAAAAAAAAAAEAAAAAAAAAAAAAAAAAAAAAABAAEABIAAAASAAAAAAAAAABFUxhdmM2MC4zMS4xMDIgbGlieDI2NAAAAAAAAAAAAAAAGP//AAAAMmF2Y0MBZAAK/+EAF2dkAAqs2V7ARAAAAwAEAAADACg8SJZYAQAEaO+Py/34+AAAAAAQcGFzcAAAAAEAAAABAAAAFGJ0cnQAAAAAAAAXoAAAF6AAAAAYc3R0cwAAAAAAAAABAAAABQAACAAAAAAUc3RzcwAAAAAAAAABAAAAAQAAADhjdHRzAAAAAAAAAAUAAAABAAAQAAAAAAEAACgAAAAAAQAAEAAAAAABAAAAAAAAAAEAAAgAAAAAHHN0c2MAAAAAAAAAAQAAAAEAAAAFAAAAAQAAAChzdHN6AAAAAAAAAAAAAAAFAAACxAAAAAwAAAAMAAAADAAAAAwAAAAUc3RjbwAAAAAAAAABAAADowAAAGJ1ZHRhAAAAWm1ldGEAAAAAAAAAIWhkbHIAAAAAAAAAAG1kaXJhcHBsAAAAAAAAAAAAAAAALWlsc3QAAAAlqXRvbwAAAB1kYXRhAAAAAQAAAABMYXZmNjAuMTYuMTAwAAAACGZyZWUAAAL8bWRhdAAAAqoGBf//ptxF6b3m2Ui3lizYINkj7u94MjY0IC0gY29yZSAxNjQgcjMxMDggMzFlMTlmOSAtIEguMjY0L01QRUctNCBBVkMgY29kZWMgLSBDb3B5bGVmdCAyMDAzLTIwMjMgLSBodHRwOi8vd3d3LnZpZGVvbGFuLm9yZy94MjY0Lmh0bWwgLSBvcHRpb25zOiBjYWJhYz0xIHJlZj0xIGRlYmxvY2s9MTowOjAgYW5hbHlzZT0weDM6MHgzIG1lPWhleCBzdWJtZT0yIHBzeT0xIHBzeV9yZD0xLjAwOjAuMDAgbWl4ZWRfcmVmPTAgbWVfcmFuZ2U9MTYgY2hyb21hX21lPTEgdHJlbGxpcz0wIDh4OGRjdD0xIGNxbT0wIGRlYWR6b25lPTIxLDExIGZhc3RfcHNraXA9MSBjaHJvbWFfcXBfb2Zmc2V0PTAgdGhyZWFkcz0xIGxvb2thaGVhZF90aHJlYWRzPTEgc2xpY2VkX3RocmVhZHM9MCBucj0wIGRlY2ltYXRlPTEgaW50ZXJsYWNlZD0wIGJsdXJheV9jb21wYXQ9MCBjb25zdHJhaW5lZF9pbnRyYT0wIGJmcmFtZXM9MyBiX3B5cmFtaWQ9MiBiX2FkYXB0PTEgYl9iaWFzPTAgZGlyZWN0PTEgd2VpZ2h0Yj0xIG9wZW5fZ29wPTAgd2VpZ2h0cD0xIGtleWludD0yNTAga2V5aW50X21pbj01IHNjZW5lY3V0PTQwIGludHJhX3JlZnJlc2g9MCByY19sb29rYWhlYWQ9MTAgcmM9Y3JmIG1idHJlZT0xIGNyZj0yMy4wIHFjb21wPTAuNjAgcXBtaW49MCBxcG1heD02OSBxcHN0ZXA9NCBpcF9yYXRpbz0xLjQwIGFxPTE6MS4wMACAAAAAEmWIhAAS/+T/BeD+9Dtfd7P/gQAAAAhBmiQYh//+4AAAAAhBnkJCCH+rgQAAAAgBnmFEP/+zgAAAAAgBnmNEP/+zgQ==', WEBM = 'data:video/webm;base64,GkXfo59ChoEBQveBAULygQRC84EIQoKEd2VibUKHgQJChYECGFOAZwEAAAAAAAI/EU2bdLpNu4tTq4QVSalmU6yBoU27i1OrhBZUrmtTrIHYTbuMU6uEElTDZ1OsggEeTbuMU6uEHFO7a1OsggIp7AEAAAAAAABZAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAVSalmsirXsYMPQkBNgI1MYXZmNjAuMTYuMTAwV0GNTGF2ZjYwLjE2LjEwMESJiECPQAAAAAAAFlSua8GuAQAAAAAAADjXgQFzxYhWTWYbz5+FRJyBACK1nIN1bmSIgQCGhVZfVlA4g4EBI+ODhAvrwgDgibCBELqBEJqBAhJUw2f8c3OgY8CAZ8iaRaOHRU5DT0RFUkSHjUxhdmY2MC4xNi4xMDBzc9ZjwItjxYhWTWYbz5+FRGfIoUWjh0VOQ09ERVJEh5RMYXZjNjAuMzEuMTAyIGxpYnZweGfIoUWjiERVUkFUSU9ORIeTMDA6MDA6MDEuMDAwMDAwMDAwAB9DtnVAhOeBAKOjgQAAgBACAJ0BKhAAEAAARwiFhYiFhIgCAgAMDWAA/v+rUICjlYEAyACxAQAFEKwAGAAYWC/0AAgAAKOVgQGQALEBAAUQrAAYABhYL/QACAAAo5WBAlgAsQEABRCsABgAGFgv9AAIAACjlYEDIACxAQAFEKwAGAAYWC/0AAgAABxTu2uRu4+zgQC3iveBAfGCAZ/wgQM=';
  function keepAwake() {
    try {
      if (navigator.wakeLock && navigator.wakeLock.request) {
        navigator.wakeLock.request('screen').then(function (l) { lock = l; l.addEventListener('release', function () { lock = null; }); }).catch(function () {});
      }
    } catch (e) {}
    try {
      if (!vid) {
        vid = d.createElement('video');
        vid.setAttribute('playsinline', ''); vid.setAttribute('muted', ''); vid.muted = true; vid.loop = true;
        vid.style.cssText = 'position:fixed;left:0;top:0;width:1px;height:1px;opacity:.01;pointer-events:none';
        var src = vid.canPlayType('video/mp4') ? MP4 : WEBM;
        vid.src = src; d.body.appendChild(vid);
      }
      var pr = vid.play(); if (pr && pr.catch) pr.catch(function () {});
    } catch (e) {}
  }
  function arm() { if (started) return; started = true; keepAwake(); }
  ['pointerdown', 'touchstart', 'click', 'keydown'].forEach(function (n) { addEventListener(n, arm, { passive: true }); });
  d.addEventListener('visibilitychange', function () { if (d.visibilityState === 'visible' && started) keepAwake(); });
  setInterval(function () { if (started && vid && vid.paused) { try { vid.play().catch(function () {}); } catch (e) {} } }, 5000);
  function add() { d.body.appendChild(b); wake(); }
  if (d.body) add(); else d.addEventListener('DOMContentLoaded', add);
})();
