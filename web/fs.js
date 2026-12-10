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
  function add() { d.body.appendChild(b); wake(); }
  if (d.body) add(); else d.addEventListener('DOMContentLoaded', add);
})();
