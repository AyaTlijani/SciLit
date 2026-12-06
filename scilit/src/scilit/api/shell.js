/* SciLit - api/shell.js
   The side bar shared by the tool (/) and "Mon espace" (/espace): navigation, counters, recent reviews,
   model status. Full on wide screens, icons only when folded, a drawer under 1100 px.
   Pages call SIDE.refresh() after a change (paper saved, note added, review finished).
   On the tool page, "Nouvelle question" calls window.newQuestion() instead of reloading. */
(function () {
  const css = `
  :root{--side-w:256px}
  body.has-side{padding-left:var(--side-w);transition:padding .2s}
  body.has-side.side-min{--side-w:78px}
  #side{position:fixed;left:0;top:0;bottom:0;width:var(--side-w);background:#eef4ea;border-right:1px solid #dde8d9;color:#1e3a2b;display:flex;flex-direction:column;
    padding:16px 14px 0;z-index:60;overflow-y:auto;overflow-x:hidden;transition:width .2s,transform .2s;font-family:"Outfit",-apple-system,"Segoe UI",sans-serif}
  #side a{color:inherit;text-decoration:none}
  #side .brand{display:flex;align-items:center;gap:10px;padding:2px 6px 16px}
  #side .brand b{font-size:1.25rem}#side .brand b i{font-style:normal;color:#2f7d5b}#side .brand small{display:block;font-size:.7rem;color:#6b7d70;margin-top:-3px}
  #side .new{display:flex;align-items:center;justify-content:center;gap:8px;background:#2f7d5b;color:#fff !important;border-radius:14px;padding:12px;font-weight:600;font-size:.92rem;
    margin-bottom:16px;box-shadow:0 10px 20px -12px rgba(47,125,91,.9);transition:.15s}
  #side .new:hover{background:#24634a;transform:translateY(-1px)}
  #side .lab{font-size:.68rem;font-weight:700;letter-spacing:.09em;text-transform:uppercase;color:#7f9284;margin:16px 10px 6px}
  #side .it{display:flex;align-items:center;gap:12px;padding:9px 11px;border-radius:12px;font-weight:500;font-size:.93rem;white-space:nowrap;color:#3d5446;transition:.15s;margin:2px 0}
  #side .it:hover{background:#e2ecdc;color:#1e3a2b}
  #side .it.on{background:#fff;color:#1e3a2b;font-weight:600;box-shadow:0 6px 16px -10px rgba(30,58,43,.45)}#side .it.on svg{color:#2f7d5b}
  #side .it svg{flex:none;color:#6b7d70}
  #side .bd{margin-left:auto;font-size:.7rem;font-weight:700;background:#dde8d9;color:#3d5446;border-radius:999px;padding:1px 8px}
  #side .bd.g{background:#2f7d5b;color:#fff}
  #side .rec{display:block;padding:8px 11px;border-radius:12px;font-size:.84rem;line-height:1.35;color:#3d5446;margin:1px 0}
  #side .rec:hover{background:#e2ecdc}#side .rec.on{background:#fff;box-shadow:0 6px 16px -10px rgba(30,58,43,.45)}
  #side .rec small{display:block;color:#8a9b8e;font-size:.72rem;margin-top:2px}
  #side .rec span{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
  #side .sbempty{font-size:.8rem;color:#8a9b8e;padding:4px 11px;text-align:left}
  #side .plant{margin-top:auto;padding-top:10px;display:flex;justify-content:center;pointer-events:none}
  #side .foot{display:flex;align-items:center;gap:8px;padding:8px 0 14px;border-top:1px solid #dde8d9}
  #side .sbst{display:flex;align-items:center;gap:8px;font-size:.76rem;color:#6b7d70;flex:1;padding:0 6px}
  #side .dot{width:8px;height:8px;border-radius:50%;background:#e3b23c;flex:none;animation:sidepulse 1.2s infinite}#side .dot.ok{background:#4caf7d;animation:none}
  @keyframes sidepulse{50%{opacity:.35}}
  #side .fold{all:unset;cursor:pointer;width:32px;height:32px;border-radius:10px;display:grid;place-items:center;color:#6b7d70}#side .fold:hover{background:#e2ecdc;color:#1e3a2b}
  body.side-min #side .txt,body.side-min #side .lab,body.side-min #side .rec,body.side-min #side .bd,body.side-min #side .brand div,body.side-min #side .sbst span,body.side-min #side .sbempty,body.side-min #side .plant{display:none}
  body.side-min #side .new{padding:12px 0}body.side-min #side .it{justify-content:center}body.side-min #side .foot{flex-direction:column;margin-top:auto}
  body.side-min #side .fold svg{transform:rotate(180deg)}
  #side-btn{display:none;position:fixed;left:12px;top:14px;z-index:70;width:42px;height:42px;border-radius:12px;border:1.5px solid #cfdccb;background:#fff;cursor:pointer;place-items:center;color:#1e3a2b}
  #side-veil{display:none;position:fixed;inset:0;background:rgba(30,58,43,.3);z-index:55}
  @media(min-width:1101px){body.has-side .topbar .logo{display:none}}
  @media(max-width:1100px){body.has-side,body.has-side.side-min{padding-left:0;--side-w:272px}
    #side{transform:translateX(-100%);box-shadow:0 0 40px rgba(0,0,0,.18)}body.side-open #side{transform:none}body.side-open #side-veil{display:block}body.side-open #side-btn{display:none}
    #side-btn{display:grid}#side .fold{display:none}body.has-side .topbar .wrap{padding-left:68px}
    body.side-min #side .txt,body.side-min #side .lab,body.side-min #side .rec,body.side-min #side .bd,body.side-min #side .brand div,body.side-min #side .sbst span,body.side-min #side .plant{display:revert}}`;

  const I = (d) => `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">${d}</svg>`;
  const ICON = {
    plus: I('<path d="M12 5v14M5 12h14"/>'),
    tool: I('<circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/>'),
    home: I('<rect x="3.5" y="3.5" width="7" height="7" rx="2"/><rect x="13.5" y="3.5" width="7" height="7" rx="2"/><rect x="3.5" y="13.5" width="7" height="7" rx="2"/><rect x="13.5" y="13.5" width="7" height="7" rx="2"/>'),
    history: I('<path d="M3.5 12a8.5 8.5 0 1 0 2.5-6"/><path d="M3.5 4v4h4M12 8v4l3 2"/>'),
    library: I('<path d="M5 4h4v16H5zM10 4h4v16h-4z"/><path d="m15.5 5 3.8-1 3 15.5-3.8.8z"/>'),
    notes: I('<path d="M6 3h9l4 4v14H6z"/><path d="M15 3v4h4M9 12h7M9 16h5"/>'),
    fold: I('<path d="m15 6-6 6 6 6"/>'),
    menu: I('<path d="M4 7h16M4 12h16M4 17h16"/>'),
  };
  // a small potted plant at the bottom of the bar
  const PLANT = `<svg width="150" height="118" viewBox="0 0 150 118" aria-hidden="true">
    <ellipse cx="75" cy="112" rx="46" ry="5" fill="#dde8d9"/>
    <path d="M75 78C73 56 66 40 50 30" stroke="#5f9e6e" stroke-width="3" fill="none" stroke-linecap="round"/>
    <path d="M75 78c1-24 8-42 26-52" stroke="#5f9e6e" stroke-width="3" fill="none" stroke-linecap="round"/>
    <path d="M75 80V24" stroke="#4f8d5f" stroke-width="3" stroke-linecap="round"/>
    <path d="M50 30c-14-2-22 6-24 14 12 3 22-2 24-14z" fill="#8cc59a"/><path d="M101 26c13-5 23 1 26 9-11 5-22 2-26-9z" fill="#7fb98d"/>
    <path d="M75 24c-6-12-2-20 6-24 4 10 2 18-6 24z" fill="#9fd1a9"/><path d="M75 48c-12-4-20 0-24 8 10 5 19 3 24-8z" fill="#6fae7f"/>
    <path d="M75 42c10-8 20-7 26-1-8 8-18 9-26 1z" fill="#8cc59a"/><path d="M62 62c-10 0-16 6-17 13 9 2 16-3 17-13z" fill="#a9d6b2"/>
    <path d="M52 78h46l-6 32H58z" fill="#e7a785"/><rect x="48" y="74" width="54" height="10" rx="4" fill="#d8906d"/></svg>`;
  const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const store = { get: (k) => { try { return localStorage.getItem(k); } catch (e) { return null; } },
                  set: (k, v) => { try { localStorage.setItem(k, v); } catch (e) {} } };
  const ago = (ts) => { const s = Date.now() / 1000 - ts; if (s < 3600) return 'il y a ' + Math.max(1, Math.floor(s / 60)) + ' min';
    if (s < 86400) return 'il y a ' + Math.floor(s / 3600) + ' h'; if (s < 7 * 86400) return 'il y a ' + Math.floor(s / 86400) + ' j';
    return new Date(ts * 1000).toLocaleDateString('fr-FR', { day: 'numeric', month: 'short' }); };

  const style = document.createElement('style'); style.textContent = css; document.head.appendChild(style);
  document.body.classList.add('has-side');
  if (store.get('scilit.side') === 'min') document.body.classList.add('side-min');

  const aside = document.createElement('aside'); aside.id = 'side';
  aside.innerHTML = `
    <a class="brand" href="/"><svg viewBox="0 0 48 48" width="36" height="36" aria-hidden="true"><rect width="48" height="48" rx="14" fill="#cfe9d9"/><rect x="11" y="9" width="20" height="26" rx="3" fill="#fff" stroke="#14294b" stroke-width="2.2"/><path d="M15 16h12M15 21h12M15 26h7" stroke="#14294b" stroke-width="2" stroke-linecap="round"/><circle cx="31" cy="30" r="8" fill="#fff" stroke="#2f7d5b" stroke-width="2.6"/><path d="m27.6 30 2.3 2.3 4-4.4" fill="none" stroke="#2f7d5b" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/><path d="m36.8 35.8 4.2 4.2" stroke="#2f7d5b" stroke-width="3" stroke-linecap="round"/></svg>
      <div><b>Sci<i>Lit</i></b><small>États de l'art vérifiés</small></div></a>
    <a class="new" href="/?new=1" title="Poser une nouvelle question">${ICON.plus}<span class="txt">Nouvelle question</span></a>
    <a class="it" data-k="tool" href="/#tool" title="Outil">${ICON.tool}<span class="txt">Outil</span></a>
    <div class="lab">Mon espace</div>
    <a class="it" data-k="home" href="/espace#home" title="Tableau de bord">${ICON.home}<span class="txt">Tableau de bord</span></a>
    <a class="it" data-k="history" href="/espace#history" title="Historique">${ICON.history}<span class="txt">Historique</span><span class="bd" id="sb-history"></span></a>
    <a class="it" data-k="library" href="/espace#library" title="Bibliothèque">${ICON.library}<span class="txt">Bibliothèque</span><span class="bd g" id="sb-library" title="à lire ou en cours"></span></a>
    <a class="it" data-k="notes" href="/espace#notes" title="Notes">${ICON.notes}<span class="txt">Notes</span><span class="bd" id="sb-notes"></span></a>
    <div class="lab">Revues récentes</div><div id="sb-recent"></div>
    <div class="plant">${PLANT}</div>
    <div class="foot"><div class="sbst" id="sb-status" title="État des modèles de recherche"><i class="dot"></i><span>Vérification…</span></div>
      <button class="fold" title="Réduire / agrandir" aria-label="Réduire la barre latérale">${ICON.fold}</button></div>`;
  document.body.prepend(aside);
  const btn = document.createElement('button'); btn.id = 'side-btn'; btn.innerHTML = ICON.menu; btn.setAttribute('aria-label', 'Menu');
  const veil = document.createElement('div'); veil.id = 'side-veil';
  document.body.append(btn, veil);
  btn.onclick = () => document.body.classList.add('side-open');
  veil.onclick = () => document.body.classList.remove('side-open');
  aside.addEventListener('click', (e) => { if (e.target.closest('a')) document.body.classList.remove('side-open'); });
  aside.querySelector('.fold').onclick = () => { const m = document.body.classList.toggle('side-min'); store.set('scilit.side', m ? 'min' : ''); };
  // "Nouvelle question" on the tool page: reset the page in place instead of reloading it
  aside.querySelector('.new').addEventListener('click', (e) => {
    if (location.pathname === '/' && typeof window.newQuestion === 'function') { e.preventDefault(); window.newQuestion(); active(); }
  });

  function active() {
    const p = location.pathname, h = location.hash.slice(1), rv = new URLSearchParams(location.search).get('review');
    const k = p.startsWith('/espace') ? (['history', 'library', 'notes'].includes(h) ? h : 'home') : (rv ? 'history' : 'tool');
    aside.querySelectorAll('.it').forEach((a) => a.classList.toggle('on', a.dataset.k === k));
    aside.querySelectorAll('.rec').forEach((a) => a.classList.toggle('on', a.dataset.id === rv));
  }
  window.addEventListener('hashchange', active);

  async function refresh() {
    try {
      const o = await (await fetch('/api/overview')).json();
      const set = (id, v) => { const e = document.getElementById(id); e.textContent = v || ''; e.style.display = v ? '' : 'none'; };
      set('sb-history', o.reviews); set('sb-library', o.to_read + o.reading); set('sb-notes', o.notes);
      document.getElementById('sb-recent').innerHTML = o.recent_reviews.length
        ? o.recent_reviews.map((r) => `<a class="rec" data-id="${r.id}" href="/?review=${r.id}" title="${esc(r.question)}"><span>${esc(r.question)}</span><small>${ago(r.created)} · ${r.n_verified}/${r.n_sentences} vérifiées</small></a>`).join('')
        : '<div class="sbempty">Vos revues apparaîtront ici.</div>';
      active();
    } catch (e) { /* the page works without the side bar data */ }
  }
  async function status() {
    const el = document.getElementById('sb-status');
    try {
      const r = await (await fetch('/ready')).json();
      el.innerHTML = r.ready ? '<i class="dot ok"></i><span>Modèles prêts</span>' : '<i class="dot"></i><span>Chargement des modèles…</span>';
      el.title = r.ready ? 'Les modèles de recherche sont chargés' : 'Premier lancement : les modèles se chargent (1 à 3 min). La recherche attendra la fin.';
      if (!r.ready) setTimeout(status, 4000);
    } catch (e) { el.innerHTML = '<i class="dot"></i><span>Serveur injoignable</span>'; setTimeout(status, 8000); }
  }
  window.SIDE = { refresh, active };
  active(); refresh(); status();
})();
