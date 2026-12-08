// Knowledge map: every published topic, linked to its parent topic and to topics it shares texts with.
(function () {
  'use strict';
  var el = document.getElementById('graph');
  if (!el) return;
  var root = document.body.getAttribute('data-root') || './';
  var panel = document.getElementById('gpanel');
  var esc = function (s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };
  var dark = window.matchMedia && matchMedia('(prefers-color-scheme: dark)').matches;
  var palette = ['#1f6b48', '#a8822f', '#2f5f8f', '#7a4b8c', '#b4533c', '#2e7d7a', '#6b7d2a', '#8c4b62', '#4b5d8c', '#8c6b3c', '#3c8c5a', '#5a5a5a'];
  if (dark) palette = ['#5cc48d', '#e0bd6b', '#7fb0e6', '#c493d6', '#e98b72', '#62c7c2', '#b5c95a', '#d98aa8', '#93a6e0', '#d8b07a', '#7fd69b', '#b0b0b0'];

  function start() {
    if (!window.ForceGraph) { setTimeout(start, 120); return; }
    fetch(root + 'data/graph.json').then(function (r) { return r.json(); }).then(draw);
  }

  function draw(d) {
    var nodes = d.n.map(function (n, i) { return { id: i, slug: n[0], name: n[1], nv: n[2], nh: n[3], g: n[4], val: Math.max(1, Math.sqrt(n[2] + n[3])) }; });
    var links = d.l.map(function (l) { return { source: l[0], target: l[1], w: l[2], parent: !!l[3] }; });
    var adj = nodes.map(function () { return []; });
    links.forEach(function (l) { adj[l.source].push([l.target, l]); adj[l.target].push([l.source, l]); });
    var dl = document.getElementById('glist');
    dl.innerHTML = nodes.map(function (n) { return '<option value="' + esc(n.name) + '">'; }).join('');
    var sel = null, hl = new Set(), settled = false;
    var t0 = new URL(location.href).searchParams.get('t');
    var color = function (n) { return palette[n.g % palette.length]; };
    var ink = dark ? '#e8efe9' : '#1c2a22';
    var G = ForceGraph()(el)
      .width(el.getBoundingClientRect().width).height(el.clientHeight)
      .graphData({ nodes: nodes, links: links })
      .backgroundColor('rgba(0,0,0,0)')
      .nodeRelSize(3.2)
      .nodeVal('val')
      .nodeLabel(function (n) { return esc(n.name) + ' · ' + (n.nv + n.nh) + ' نصًا'; })
      .linkColor(function (l) {
        if (sel !== null && (l.source.id === sel || l.target.id === sel)) return dark ? 'rgba(224,189,107,.9)' : 'rgba(168,130,47,.85)';
        return dark ? 'rgba(160,190,170,.16)' : 'rgba(30,60,45,.12)';
      })
      .linkWidth(function (l) { return sel !== null && (l.source.id === sel || l.target.id === sel) ? 2 : l.parent ? 1 : 0.6; })
      .nodeCanvasObjectMode(function () { return 'after'; })
      .nodeCanvasObject(function (n, ctx, scale) {
        var show = n.val > 9 || (n.val > 5 && scale > 1.6) || scale > 3 || hl.has(n.id) || n.id === sel;
        if (!show) return;
        var fs = Math.max(11 / scale, (n.id === sel ? 15 : 12) / scale);
        ctx.font = (n.id === sel ? '700 ' : '500 ') + fs + 'px "IBM Plex Sans Arabic", sans-serif';
        ctx.textAlign = 'center'; ctx.textBaseline = 'top';
        ctx.direction = 'rtl';
        var r = Math.sqrt(n.val) * 3.2;
        ctx.lineWidth = 3 / scale; ctx.strokeStyle = dark ? 'rgba(13,21,18,.85)' : 'rgba(255,253,248,.9)';
        ctx.strokeText(n.name, n.x, n.y + r + 1 / scale);
        ctx.fillStyle = ink; ctx.fillText(n.name, n.x, n.y + r + 1 / scale);
      })
      .nodeColor(function (n) {
        if (sel === null) return color(n);
        return n.id === sel || hl.has(n.id) ? color(n) : (dark ? 'rgba(120,140,130,.12)' : 'rgba(120,130,125,.12)');
      })
      .onNodeClick(function (n) { focus(n.id, true); })
      .onBackgroundClick(function () { clear(); })
      .cooldownTicks(220)
      .onEngineStop(settle)
      .d3VelocityDecay(0.3);
    G.d3Force('charge').strength(-38);
    G.d3Force('link').distance(function (l) { return l.parent ? 26 : 40; });
    function settle() {
      if (settled) return; settled = true;
      var n0 = t0 && nodes.filter(function (x) { return x.slug === t0; })[0];
      if (n0) focus(n0.id, false); else G.zoomToFit(600, 30);
    }
    setTimeout(settle, 3500);
    var size = function () { G.width(el.getBoundingClientRect().width).height(el.clientHeight); };
    size(); addEventListener('resize', size);

    function clear() {
      sel = null; hl = new Set();
      panel.innerHTML = '<p class="small">اضغط أي دائرة في الخريطة. حجم الدائرة يدل على عدد النصوص، ولونها على الباب الذي ينتمي إليه.</p>';
      G.nodeColor(G.nodeColor());
    }
    function focus(id, fromClick) {
      var n = nodes[id];
      sel = id; hl = new Set(adj[id].map(function (x) { return x[0]; }));
      var nb = adj[id].slice().sort(function (a, b) { return (b[1].parent - a[1].parent) || (b[1].w - a[1].w); });
      panel.innerHTML = '<h3>' + esc(n.name) + '</h3>' +
        '<p class="small">' + n.nv + ' آية · ' + n.nh + ' حديثًا صحيحًا · الباب: ' + esc(d.g[n.g] || '') + '</p>' +
        '<p><a class="btn" href="' + root + 'topics/' + n.slug + '/">افتح آيات وأحاديث الموضوع</a></p>' +
        (nb.length ? '<h4>يرتبط بـ</h4><ul class="chips">' + nb.slice(0, 24).map(function (x) {
          var m = nodes[x[0]];
          return '<li><a href="#" data-id="' + m.id + '">' + esc(m.name) + (x[1].parent ? '' : ' <small>' + x[1].w + '</small>') + '</a></li>';
        }).join('') + '</ul><p class="small">الرقم: عدد النصوص المشتركة بين الموضوعين.</p>' : '');
      G.nodeColor(G.nodeColor());
      G.centerAt(n.x, n.y, 600); G.zoom(fromClick ? Math.max(G.zoom(), 1.8) : 2, 600);
      if (window.innerWidth < 820 && !fromClick) panel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
    panel.addEventListener('click', function (e) {
      var a = e.target.closest('[data-id]'); if (!a) return;
      e.preventDefault(); focus(+a.getAttribute('data-id'), false);
    });
    var q = document.getElementById('gq');
    var find = function () {
      var v = q.value.trim(); if (!v) return;
      var n = nodes.filter(function (x) { return x.name === v; })[0] || nodes.filter(function (x) { return x.name.indexOf(v) >= 0; })[0];
      if (n) focus(n.id, false);
    };
    q.addEventListener('change', find);
    q.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); find(); } });
    document.getElementById('greset').addEventListener('click', function () { q.value = ''; clear(); G.zoomToFit(600, 30); });
  }
  start();
})();
