/* Přepínač vzhledu (automaticky / světlý / tmavý) pro všechny stránky se styly ui.css */
(function () {
  var d = document, de = d.documentElement, KEY = 'apex_theme';
  function get() { try { return localStorage.getItem(KEY) || 'auto'; } catch (e) { return 'auto'; } }
  function apply(m) { if (m === 'auto') de.removeAttribute('data-theme'); else de.setAttribute('data-theme', m); }
  apply(get());
  function isDark() { var m = get(); return m === 'dark' || (m === 'auto' && matchMedia('(prefers-color-scheme: dark)').matches); }
  function add() {
    var host = d.querySelector('header .in'); if (!host) return;
    var b = d.createElement('button'); b.type = 'button'; b.className = 'themebtn'; b.setAttribute('aria-label', 'Přepnout světlý/tmavý vzhled');
    function paint() { b.textContent = isDark() ? '☀' : '☾'; b.title = isDark() ? 'Světlý vzhled' : 'Tmavý vzhled'; }
    b.onclick = function () { var n = isDark() ? 'light' : 'dark'; try { localStorage.setItem(KEY, n); } catch (e) {} apply(n); paint(); };
    paint(); host.appendChild(b);
  }
  if (d.body) add(); else d.addEventListener('DOMContentLoaded', add);
})();
