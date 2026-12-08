// Noor Al-Quran website: search (Quran, topics, words, tafsir, hadith), Ramadan khatma planner, group khatma helper.
// Everything runs in this browser; nothing is sent anywhere.
(function () {
  'use strict';
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var esc = function (s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };
  var fold = function (s) {
    return String(s || '').toLowerCase()
      .replace(/[ؐ-ًؚ-ٰٟۖ-ۭـ‌-‏]/g, '')
      .replace(/[أإآٱ]/g, 'ا').replace(/ى/g, 'ي').replace(/ة/g, 'ه').replace(/ؤ/g, 'و').replace(/ئ/g, 'ي')
      .replace(/[٠-٩]/g, function (d) { return '٠١٢٣٤٥٦٧٨٩'.indexOf(d); })
      .replace(/[^ء-ي0-9a-z: ]+/g, ' ').replace(/\s+/g, ' ').trim();
  };
  var core = function (w) {
    if (/^[وفب]?الله(م)?$/.test(w)) return w;
    return w.replace(/^(?:وال|بال|فال|كال|لل|ال)(?=...)/, '');
  };
  var shard = function (t) { return Array.from(t.slice(0, 2)).map(function (c) { return c.charCodeAt(0).toString(16); }).join(''); };
  var ayat = function (n) { return n === 1 ? 'آية واحدة' : n === 2 ? 'آيتان' : n <= 10 ? n + ' آيات' : n + ' آية'; };
  var root = document.body.getAttribute('data-root') || './';
  var getJSON = function (u) { return fetch(root + u).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }); };

  // ---------- Search ----------
  var box = $('#q');
  if (box) {
    var out = $('#hits'), data = null, loading = null, tafsir = null, mode = 'q';
    var load = function () {
      if (data) return Promise.resolve(data);
      if (!loading) loading = getJSON('data/search.json').then(function (d) {
        d.tf = d.t.map(function (t) { return fold(t[1] + ' ' + t[2]); });
        d.wf = d.w.map(function (w) { return ' ' + fold(w[1]) + ' ' + w[2] + ' '; });
        data = d; return d;
      });
      return loading;
    };
    var vlink = function (s, a) { return root + 'quran/' + s + '/' + a + '/'; };
    var topicChips = function (d, ids) {
      if (!ids || !ids.length) return '';
      return '<ul class="chips">' + ids.slice(0, 5).map(function (i) {
        var t = d.t[i]; return '<li><a href="' + root + 'topics/' + t[0] + '/">' + esc(t[1]) + '</a></li>';
      }).join('') + '</ul>';
    };
    var verseCard = function (d, v) {
      return '<li class="card"><p class="q">' + esc(v[2]) + '</p><div class="ref"><b><a href="' + vlink(v[0], v[1]) + '">' + esc(d.s[v[0] - 1]) + ' ' + v[1] + '</a></b>' +
        '<a href="' + vlink(v[0], v[1]) + '">التفسير والروابط</a></div>' + topicChips(d, d.vt[v[0] + ':' + v[1]]) + '</li>';
    };
    var parse = function (raw) {
      var q = fold(raw);
      var words = q.split(' ').filter(function (w) { return w.length > 1; });
      var phrase = /^["«].+["»]$/.test(raw.trim()) ? fold(raw.trim().slice(1, -1)) : null;
      return { q: q, words: words, core: words.map(core), phrase: phrase };
    };
    var setURL = function (raw) {
      var url = new URL(location.href);
      if (raw) url.searchParams.set('q', raw); else url.searchParams.delete('q');
      if (mode !== 'q') url.searchParams.set('in', mode); else url.searchParams.delete('in');
      history.replaceState(null, '', url);
    };
    var runQuran = function (raw, P) {
      return load().then(function (d) {
        var html = '', q = P.q;
        var m = q.match(/^(\d{1,3})\s*[: ]\s*(\d{1,3})$/), direct = null;
        if (m) direct = [+m[1], +m[2]];
        else {
          var sm = q.match(/^(?:سوره\s+)?(.+?)\s+(\d{1,3})$/);
          if (sm) { var si = d.sf.indexOf(sm[1].replace(/^ال/, '')); if (si >= 0) direct = [si + 1, +sm[2]]; }
          var so = q.match(/^(?:سوره\s+)?(.+)$/);
          if (!direct && so) { var sj = d.sf.indexOf(so[1].replace(/^ال/, '')); if (sj >= 0) html += '<h2>السورة</h2><ul class="rel"><li><a href="' + root + 'quran/' + (sj + 1) + '/"><b>سورة ' + esc(d.s[sj]) + '</b><span>اقرأها كاملة مع التفسير</span></a></li></ul>'; }
        }
        if (direct) {
          var dv = d.v.filter(function (v) { return v[0] === direct[0] && v[1] === direct[1]; })[0];
          if (dv) html += '<h2>الآية</h2><ul class="list">' + verseCard(d, dv) + '</ul>';
        }
        var tops = [];
        d.tf.forEach(function (tf, i) { if (P.core.length && P.core.every(function (w) { return tf.indexOf(w) >= 0; })) tops.push(i); });
        var rank = function (i) {
          var lab = fold(d.t[i][1]);
          return lab === q ? 0 : lab.indexOf(q) >= 0 || P.core.every(function (w) { return lab.indexOf(w) >= 0; }) ? 1 : 2;
        };
        tops.sort(function (a, b) { return rank(a) - rank(b) || d.t[b][3] - d.t[a][3]; });
        if (tops.length) {
          html += '<h2>موضوعات</h2><ul class="rel">' + tops.slice(0, 12).map(function (i) {
            var t = d.t[i];
            return '<li><a href="' + root + 'topics/' + t[0] + '/"><b>' + esc(t[1]) + '</b><span>' + t[3] + ' نصًا من القرآن والسنة</span></a></li>';
          }).join('') + '</ul>';
        }
        if (P.core.length === 1) {
          var w0 = P.core[0], ws = [];
          d.wf.forEach(function (f, i) { if (f.indexOf(' ' + w0 + ' ') >= 0 || f.indexOf(' ' + P.words[0] + ' ') >= 0) ws.push(i); });
          if (ws.length) html += '<h2>كلمات القرآن</h2><ul class="chips">' + ws.slice(0, 12).map(function (i) {
            var w = d.w[i]; return '<li><a href="' + root + 'words/' + w[0] + '/">' + esc(w[1]) + ' <small>' + w[3] + '</small></a></li>';
          }).join('') + '</ul>';
        }
        var hits = d.v.filter(function (v) {
          if (P.phrase) return v[3].indexOf(P.phrase) >= 0;
          return P.core.length && P.core.every(function (w) { return v[3].indexOf(w) >= 0; });
        });
        if (hits.length) {
          html += '<h2>آيات</h2><p class="count">' + ayat(hits.length) + (hits.length > 60 ? '، هذه أول 60 منها. أضف كلمة لتضييق البحث.' : '') + '</p>' +
            '<ul class="list">' + hits.slice(0, 60).map(function (v) { return verseCard(d, v); }).join('') + '</ul>';
        }
        html += '<p class="more">ابحث عن «' + esc(raw) + '» أيضًا في <a href="#" data-go="t">التفسير الميسر</a> و<a href="#" data-go="h">الأحاديث الصحيحة</a>.</p>';
        return html;
      });
    };
    var runTafsir = function (raw, P) {
      return load().then(function (d) {
        if (!tafsir) return getJSON('data/tafsir.json').then(function (t) { tafsir = t.map(fold); tafsir.raw = t; return d; });
        return d;
      }).then(function (d) {
        var hits = [];
        tafsir.forEach(function (f, i) {
          var ok = P.phrase ? f.indexOf(P.phrase) >= 0 : P.core.length && P.core.every(function (w) { return f.indexOf(w) >= 0; });
          if (ok) hits.push(i);
        });
        if (!hits.length) return '<p class="note">لم نجد «' + esc(raw) + '» في التفسير الميسر.</p>';
        return '<h2>في التفسير الميسر</h2><p class="count">' + ayat(hits.length) + (hits.length > 40 ? '، هذه أول 40 منها.' : '') + '</p><ul class="list">' +
          hits.slice(0, 40).map(function (i) {
            var v = d.v[i];
            return '<li class="card"><p class="q">' + esc(v[2]) + '</p><details open><summary>التفسير الميسر</summary><p>' + esc(tafsir.raw[i]) + '</p></details>' +
              '<div class="ref"><b><a href="' + vlink(v[0], v[1]) + '">' + esc(d.s[v[0] - 1]) + ' ' + v[1] + '</a></b></div></li>';
          }).join('') + '</ul>';
      });
    };
    var runHadith = function (raw, P) {
      var toks = (P.phrase ? P.phrase.split(' ') : P.words).filter(function (w) { return w.length > 1; }).map(core);
      if (!toks.length) return Promise.resolve('');
      var shards = {};
      toks.forEach(function (t) { shards[shard(t)] = 1; });
      return Promise.all(Object.keys(shards).map(function (k) {
        return getJSON('data/h/i/' + k + '.json').then(function (j) { return [k, j]; }, function () { return [k, {}]; });
      })).then(function (res) {
        var idx = {}; res.forEach(function (r) { idx[r[0]] = r[1]; });
        var sets = toks.map(function (t) { return idx[shard(t)][t] || []; });
        sets.sort(function (a, b) { return a.length - b.length; });
        var hits = sets[0].filter(function (i) { return sets.every(function (s) { return s.indexOf(i) >= 0; }); });
        if (!hits.length) return '<p class="note">لم نجد «' + esc(raw) + '» في أحاديث الصحيحين. جرّب كلمة واحدة أو صيغة أخرى للكلمة.</p>';
        var shown = hits.slice(0, 30), blocks = {};
        shown.forEach(function (i) { blocks[Math.floor(i / 100)] = 1; });
        return Promise.all(Object.keys(blocks).map(function (b) { return getJSON('data/h/t/' + b + '.json').then(function (j) { return [b, j]; }); })).then(function (rs) {
          var tx = {}; rs.forEach(function (r) { tx[r[0]] = r[1]; });
          var cards = shown.map(function (i) {
            var h = tx[Math.floor(i / 100)][i % 100];
            if (P.phrase && fold(h[2]).indexOf(P.phrase) < 0) return '';
            return '<li class="card"><p class="h">' + esc(h[2]) + '</p><div class="ref"><b>' + esc(h[0]) + '</b><a href="' + esc(h[1]) + '" rel="noopener">الحديث بإسناده</a></div></li>';
          }).join('');
          return '<h2>في صحيحي البخاري ومسلم</h2><p class="count">' + hits.length + ' حديثًا فيها هذه الكلمات' + (hits.length > 30 ? '، هذه أول 30 منها.' : '.') + '</p><ul class="list">' + cards + '</ul>';
        });
      });
    };
    var run = function () {
      var raw = box.value.trim();
      setURL(raw);
      if (!raw) { out.innerHTML = ''; return; }
      var P = parse(raw);
      out.innerHTML = '<p class="count">جارٍ البحث…</p>';
      (mode === 't' ? runTafsir : mode === 'h' ? runHadith : runQuran)(raw, P).then(function (html) {
        out.innerHTML = html || '<p class="note">لم نجد نتيجة. جرّب كلمة أقصر، أو اسم موضوع مثل «الصبر».</p>';
      }, function () { out.innerHTML = '<p class="note">تعذّر تحميل البحث. تحقق من الاتصال وحاول مرة أخرى.</p>'; });
    };
    var setMode = function (m) {
      mode = m;
      document.querySelectorAll('.tabs [data-in]').forEach(function (b) { b.setAttribute('aria-selected', b.getAttribute('data-in') === m ? 'true' : 'false'); });
      run();
    };
    document.querySelectorAll('.tabs [data-in]').forEach(function (b) { b.addEventListener('click', function () { setMode(b.getAttribute('data-in')); }); });
    out.addEventListener('click', function (e) { var g = e.target.closest('[data-go]'); if (g) { e.preventDefault(); setMode(g.getAttribute('data-go')); scrollTo(0, 0); } });
    var timer = null;
    box.addEventListener('input', function () { clearTimeout(timer); timer = setTimeout(run, mode === 'q' ? 250 : 500); });
    box.form.addEventListener('submit', function (e) { e.preventDefault(); run(); });
    document.querySelectorAll('[data-try]').forEach(function (b) {
      b.addEventListener('click', function () { box.value = b.getAttribute('data-try'); run(); box.focus(); });
    });
    var sp = new URL(location.href).searchParams;
    if (sp.get('in') === 't' || sp.get('in') === 'h') mode = sp.get('in');
    document.querySelectorAll('.tabs [data-in]').forEach(function (b) { b.setAttribute('aria-selected', b.getAttribute('data-in') === mode ? 'true' : 'false'); });
    if (sp.get('q')) { box.value = sp.get('q'); run(); }
  }

  // ---------- Ramadan khatma planner ----------
  var plan = $('#plan');
  if (plan) {
    var P = JSON.parse($('#pagedata').textContent);
    var juzOf = function (p) { var j = 1; for (var i = 0; i < P.j.length; i++) if (P.j[i] <= p) j = i + 1; return j; };
    var at = function (p) { return 'ص ' + p + ' <small>' + esc(P.t[p - 1]) + '، الجزء ' + juzOf(p) + '</small>'; };
    var draw = function () {
      var k = Math.max(1, Math.min(10, +$('#k').value || 1)), days = Math.max(1, Math.min(60, +$('#days').value || 30));
      var split = $('#split').checked, startVal = $('#start').value;
      var total = 604 * k, per = total / days, rows = [];
      var d0 = startVal ? new Date(startVal + 'T12:00:00') : null;
      var prayers = ['الفجر', 'الظهر', 'العصر', 'المغرب', 'العشاء'];
      for (var d = 0; d < days; d++) {
        var a = Math.round(d * per), b = Math.round((d + 1) * per) - 1;
        var date = d0 ? new Date(d0.getTime() + d * 864e5).toLocaleDateString('ar', { weekday: 'long', day: 'numeric', month: 'long' }) : '';
        var cell = function (x, y) {
          var kx = Math.floor(x / 604) + 1, px = x % 604 + 1, py = y % 604 + 1;
          return (k > 1 ? '<small>الختمة ' + kx + '</small><br>' : '') + 'من ' + at(px) + '<br>إلى ' + at(py);
        };
        var pages = b - a + 1, extra = '';
        if (split) {
          var parts = [];
          for (var s = 0; s < 5; s++) {
            var x = a + Math.round(s * pages / 5), y = a + Math.round((s + 1) * pages / 5) - 1;
            if (y >= x) parts.push(prayers[s] + ': ص ' + (x % 604 + 1) + '–' + (y % 604 + 1));
          }
          extra = '<br><small>' + parts.join(' · ') + '</small>';
        }
        rows.push('<tr><td>' + (d + 1) + (date ? '<br><small>' + date + '</small>' : '') + '</td><td>' + cell(a, b) + extra + '</td><td>' + pages + '</td></tr>');
      }
      $('#summary').textContent = 'تقرأ نحو ' + Math.round(per) + ' صفحة في اليوم' + (split ? '، أي نحو ' + Math.max(1, Math.round(per / 5)) + ' صفحات بعد كل صلاة' : '') + '.';
      plan.innerHTML = '<table><thead><tr><th>اليوم</th><th>الورد</th><th>صفحات</th></tr></thead><tbody>' + rows.join('') + '</tbody></table>';
    };
    ['#k', '#days', '#split', '#start'].forEach(function (s) { $(s).addEventListener('input', draw); $(s).addEventListener('change', draw); });
    var pr = $('#print'); if (pr) pr.addEventListener('click', function () { window.print(); });
    draw();
  }

  // ---------- Group khatma helper ----------
  var names = $('#names');
  if (names) {
    var make = function () {
      var list = names.value.split(/\n|،|,/).map(function (s) { return s.trim(); }).filter(Boolean);
      var title = $('#gtitle').value.trim() || 'ختمة جماعية';
      if (!list.length) { $('#gout').textContent = ''; $('#gwa').hidden = true; return; }
      var lines = [], n = list.length, j = 1;
      for (var i = 0; i < n; i++) {
        var cnt = Math.floor(30 / n) + (i < 30 % n ? 1 : 0);
        if (cnt <= 0) { lines.push('• ' + list[i] + ': (لا جزء، العدد أكبر من 30)'); continue; }
        var from = j, to = j + cnt - 1; j = to + 1;
        lines.push('• ' + list[i] + ': ' + (from === to ? 'الجزء ' + from : 'الأجزاء ' + from + '–' + to));
      }
      var text = '📖 ' + title + '\n\n' + lines.join('\n') + '\n\nإذا أنهيت جزءك اكتب «تم» هنا. نسأل الله القبول.';
      $('#gout').textContent = text;
      var wa = $('#gwa'); wa.hidden = false; wa.href = 'https://wa.me/?text=' + encodeURIComponent(text);
    };
    names.addEventListener('input', make); $('#gtitle').addEventListener('input', make);
    make();
  }
})();
