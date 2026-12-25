/* The chart of the sheet: this season as a strong line over earlier seasons in thin lines,
   from week 27 to week 26, and behind them the five steps as pale bands. The bands are the scale:
   no figures stand beside them. The figures are in the reading for any week by pointer, finger or
   arrow keys, in a table and in the description for screen readers. */
(function () {
  'use strict';
  var T = window.Tautisaa = window.Tautisaa || {};
  var NS = 'http://www.w3.org/2000/svg';
  var WEEKS = 52;                      /* the axis runs from 0 (week 27) to 52 */
  var LEFT = 8, RIGHT = 10, TOP = 22, BOTTOM = 24, HEIGHT = 216;          /* at the left there is room for half a dot */
  var SYMBOL = 20;                     /* the weather symbol of a band, where the band is that high */
  var NOW = 20;                        /* and the one beside the word "now", with the sky it lies on */

  function draw(parent, tag, attributes, text) {
    var element = document.createElementNS(NS, tag);
    Object.keys(attributes).forEach(function (key) { element.setAttribute(key, attributes[key]); });
    if (text !== undefined) { element.textContent = text; }
    parent.appendChild(element);
    return element;
  }

  /* Where a week falls in its season, counted in weeks from the Monday of week 27. */
  function place(season, week) {
    var year = week >= 27 ? season : season + 1;
    return Math.round((T.monday(year, week) - T.monday(season, 27)) / 6048e5);
  }

  /* {season: [[week, value], ...]} as lines, the oldest season first. Every point is the mean of its week
     and the one before it in the file, as in the level: it passes over the holidays, and for wastewater
     it is of two samples. Where a week has two samples, the later point stands. */
  function linesOf(seasons) {
    var before = null;
    return Object.keys(seasons).map(Number).sort(function (a, b) { return a - b; }).map(function (season) {
      var points = [];
      seasons[season].forEach(function (pair) {
        if (before !== null) {
          var at = place(season, pair[0]);
          if (points.length && points[points.length - 1].at === at) { points.pop(); }
          points.push({ at: at, week: pair[0], value: (before + pair[1]) / 2 });
        }
        before = pair[1];
      });
      return { season: season, points: points };
    }).filter(function (line) { return line.points.length; });
  }

  /* The table and the reading match the seasons by the number of the week and not by place: after a week 53
     every week stands one place later than in the other years. */
  function inWeek(line, week) { return line.points.filter(function (p) { return p.week === week; })[0] || null; }

  function seasonName(year) { return year + '\u2013' + String(year + 1).slice(2); }

  /* `options`: lang; title, the short one above the chart; unit, the long one with the unit, for the figures; edges and
     symbols of the steps; level, the present one, or null in fog; now, its symbol on its sky. */
  T.chart = function (host, seasons, options) {
    var lang = options.lang, words = T.words[lang], fog = typeof options.level !== 'number';
    var lines = linesOf(seasons);
    if (!lines.length) { return false; }
    var current = lines[lines.length - 1];
    var earlier = lines.slice(0, -1);
    var top = Math.max.apply(null, lines.map(function (line) {
      return Math.max.apply(null, line.points.map(function (p) { return p.value; }));
    }));
    var highest = null;
    earlier.forEach(function (line) {
      line.points.forEach(function (p) { if (!highest || p.value > highest.point.value) { highest = { line: line, point: p }; } });
    });
    var last = current.points[current.points.length - 1];

    var box = T.make('figure', 'chart');
    box.appendChild(T.make('figcaption', 'chart-title', options.title));
    var key = T.make('div', 'chart-key');
    [['now-line', words.thisSeason], earlier.length ? ['old-line', words.earlier] : null].forEach(function (entry) {
      if (!entry) { return; }
      var item = T.make('span');
      item.appendChild(T.make('i', entry[0]));
      item.appendChild(document.createTextNode(entry[1]));
      key.appendChild(item);
    });
    box.appendChild(key);

    var plot = T.make('div', 'plot');
    plot.tabIndex = 0;
    plot.setAttribute('role', 'img');
    plot.setAttribute('aria-label', options.unit + '. ' + words.thisSeason + ', ' + words.weekShort(last.week) + ': ' +
      T.number(last.value, lang) + '.' + (highest ? ' ' + words.earlier + ', ' + words.highest + ' ' + seasonName(highest.line.season) + ': ' +
      T.number(highest.point.value, lang) + '.' : ''));
    box.appendChild(plot);
    host.appendChild(box);

    var tip = T.make('div', 'tip');
    tip.hidden = true;
    var shown = null, scaleX, scaleY, svg, hair, spots;

    function paint() {
      var width = Math.max(240, Math.round(plot.clientWidth));
      var right = options.edges ? SYMBOL + 8 : RIGHT;
      scaleX = function (at) { return LEFT + (width - LEFT - right) * at / WEEKS; };
      scaleY = function (v) { return TOP + (HEIGHT - TOP - BOTTOM) * (1 - v / (top || 1)); };

      plot.textContent = '';
      svg = draw(plot, 'svg', { viewBox: '0 0 ' + width + ' ' + HEIGHT, width: width, height: HEIGHT, 'aria-hidden': 'true', focusable: 'false' });
      /* the five steps as bands, the highest of them up to the top of the picture */
      (options.edges ? [0].concat(options.edges) : []).forEach(function (start, level, starts) {
        var bottom = scaleY(start), up = level < 4 ? Math.max(0, scaleY(starts[level + 1])) : 0;
        if (bottom <= up) { return; }
        draw(svg, 'rect', { x: 0, y: up, width: width, height: bottom - up, 'class': 'band s' + level });
        if (bottom - up >= SYMBOL) {
          draw(svg, 'image', { href: options.symbols[level], x: width - SYMBOL - 4, y: (up + bottom - SYMBOL) / 2, width: SYMBOL, height: SYMBOL, 'class': 'band-symbol' });
        }
      });
      var ground = Math.round(scaleY(0)) + 0.5;
      draw(svg, 'line', { x1: 0, x2: width, y1: ground, y2: ground, 'class': 'base' });

      /* every second month, or every third where the names would touch */
      var start = T.monday(current.season, 27);
      var every = width < 330 ? 3 : 2;
      for (var m = 0; m < 12; m += every) {
        var middle = Date.UTC(current.season, 6 + m, 15);
        var x = scaleX((middle - start) / 6048e5);
        var month = draw(svg, 'text', { x: x, y: HEIGHT - 6, 'text-anchor': 'middle' }, words.months[(6 + m) % 12]);
        if (!m) { month.setAttribute('x', Math.max(x, month.getBBox().width / 2)); }          /* whole at the edge */
      }

      function trace(line, className) {
        var d = '', before = null;
        line.points.forEach(function (p) {
          d += (before === null || p.at - before > 5 ? 'M' : 'L') + scaleX(p.at).toFixed(1) + ' ' + scaleY(p.value).toFixed(1);
          before = p.at;
        });
        draw(svg, 'path', { d: d, 'class': className, 'data-season': line.season });
      }
      /* Does the line run through this box? */
      function crosses(line, from, to, up, down) {
        return line.points.some(function (p, i) {
          var q = line.points[i + 1];
          return q && scaleX(q.at) > from && scaleX(p.at) < to && scaleY(Math.min(p.value, q.value)) > up && scaleY(Math.max(p.value, q.value)) < down;
        });
      }
      earlier.forEach(function (line) { if (!highest || line !== highest.line) { trace(line, 'old-season'); } });
      if (highest) { trace(highest.line, 'old-season top-season'); }
      hair = draw(svg, 'line', { x1: 0, x2: 0, y1: TOP - 8, y2: HEIGHT - BOTTOM, 'class': 'hair', visibility: 'hidden' });
      trace(current, 'halo');
      trace(current, 'this-season');

      var ex = scaleX(last.at), ey = scaleY(last.value);
      var dot = draw(svg, 'circle', { cx: ex, cy: ey, r: 5.5, 'class': 'dot' });
      /* The word "now" and no figure: this is a two-week mean, and under the chart stands that of the latest week.
         In fog the last point may be weeks old, and carries its week instead.
         After the word stands the symbol of the level on its sky, as in the head of the sheet: the band behind the dot may
         be too low for a symbol of its own, and without the sky a pale cloud is lost among the lines.
         Both stand beside the dot, on the side of the weeks gone by. Where this season's own line
         would run through them, they stand on the other side; without room there, above the dot. */
      var now = draw(svg, 'text', { x: 0, y: 0, 'class': 'last' }, fog ? words.weekShort(last.week) : words.now);
      var wordWidth = now.getBBox().width, long = wordWidth + (fog ? 0 : 3 + NOW);
      var wordX = ex - 11 - long, wordY = Math.max(15, ey + 1);
      if (wordX < LEFT + 4 || crosses(current, wordX - 4, wordX + long + 2, ey - 14, ey + 6)) {
        if (ex + 11 + long <= width - right) { wordX = ex + 11; } else {
          wordX = ex + 6 - long;
          wordY = Math.max(15, ey - 12);
        }
      }
      now.setAttribute('x', wordX);
      now.setAttribute('y', wordY);
      if (!fog) {
        var middleX = wordX + wordWidth + 3 + NOW / 2, middleY = wordY - 5, sign = draw(svg, 'g', { 'class': 'now-symbol s' + options.level });
        draw(sign, 'circle', { cx: middleX, cy: middleY, r: NOW / 2 - 0.5 });
        draw(sign, 'image', { href: options.now, x: middleX - 0.42 * NOW, y: middleY - 0.42 * NOW, width: 0.84 * NOW, height: 0.84 * NOW });
      }
      /* One or two earlier lines each have their name: above the peak, or where that place is taken, at the next highest
         point of the line that has room above, below or beside it. Of more lines only the highest has a name, at its
         peak, and the name says that it is the highest; where the present reaches that peak, only the present is named. */
      var every = earlier.length <= 2;
      var taken = [dot.getBBox(), { x: wordX, y: wordY - 5 - NOW / 2, width: long, height: NOW }];
      function distance(line, x, y) {
        return Math.min.apply(null, line.points.map(function (p) { return Math.hypot(scaleX(p.at) - x, scaleY(p.value) - y); }));
      }
      (every ? earlier : [highest.line]).forEach(function (line) {
        var name = draw(svg, 'text', { x: 0, y: 0, 'text-anchor': 'middle', 'class': 'name', 'data-season': line.season },
          (every ? '' : words.highest + ' ') + seasonName(line.season));
        var size = name.getBBox(), half = size.width / 2, best = null;
        line.points.slice().sort(function (a, b) { return b.value - a.value; }).slice(0, every ? undefined : 1).forEach(function (p, i) {
          [[0, -7], [0, 17], [half + 8, 5], [-half - 8, 5]].slice(0, every ? 4 : 1).forEach(function (off, k) {
            var x = Math.max(LEFT + half, Math.min(width - right - half, scaleX(p.at) + off[0]));
            var y = Math.max(11, scaleY(p.value) + off[1]), cost = i / 100 + k / 10;
            var place = { x: x - half, y: y + size.y, width: size.width, height: size.height };
            /* from the word to its point: the line of this season must not run between them either */
            var up = Math.min(place.y, scaleY(p.value) - 3), down = Math.max(place.y + place.height, scaleY(p.value) + 3);
            if (taken.some(function (other) { return touch(place, other); }) || down > HEIGHT - BOTTOM) { cost += 100; }
            if (crosses(current, place.x, place.x + place.width, up, down)) { cost += 50; }
            if (every) {
              earlier.forEach(function (other) {
                var middle = place.y + place.height / 2;
                if (crosses(other, place.x, place.x + place.width, place.y + 2, place.y + place.height - 2)) { cost += 10; }
                if (other !== line && distance(other, x, middle) <= distance(line, x, middle)) { cost += 20; }
              });
            }
            if (!best || cost < best.cost) { best = { x: x, y: y, cost: cost, place: place }; }
          });
        });
        if (!every && best.cost >= 50) { name.remove(); return; }
        name.setAttribute('x', best.x);
        name.setAttribute('y', best.y);
        taken.push(best.place);
      });
      spots = draw(svg, 'g', {});
      plot.appendChild(tip);
    }

    var newYear = place(current.season, 1);

    function show(at) {
      at = Math.max(0, Math.min(newYear + 25, at));
      var week = at < newYear ? 27 + at : at - newYear + 1;
      var rows = [current].concat(earlier.slice().reverse()).map(function (line) { return { line: line, point: inWeek(line, week) }; })
        .filter(function (row) { return row.point; });
      if (!rows.length) { return hide(); }
      shown = at;
      var x = scaleX(at);
      hair.setAttribute('x1', x);
      hair.setAttribute('x2', x);
      hair.setAttribute('visibility', 'visible');
      spots.textContent = '';
      if (rows[0].line === current) { draw(spots, 'circle', { cx: x, cy: scaleY(rows[0].point.value), r: 5, 'class': 'dot' }); }

      tip.textContent = '';
      tip.appendChild(T.make('b', null, words.week(week)));
      rows.forEach(function (row) {
        var line = T.make('div', row.line === current ? 'is-now' : null);
        line.appendChild(T.make('i'));
        line.appendChild(T.make('span', null, seasonName(row.line.season)));
        line.appendChild(T.make('strong', null, T.number(row.point.value, lang)));
        tip.appendChild(line);
      });
      tip.hidden = false;
      var room = plot.clientWidth, wide = tip.offsetWidth;
      tip.style.left = Math.max(0, Math.min(room - wide, x > room / 2 ? x - wide - 12 : x + 12)) + 'px';
      return null;
    }

    function hide() {
      shown = null;
      tip.hidden = true;
      if (hair) { hair.setAttribute('visibility', 'hidden'); }
      if (spots) { spots.textContent = ''; }
      return null;
    }

    function follow(event) {
      var box2 = plot.getBoundingClientRect();
      var from = scaleX(0), to = scaleX(WEEKS);
      show(Math.round((event.clientX - box2.left - from) / (to - from) * WEEKS));
    }
    plot.addEventListener('pointermove', follow);
    plot.addEventListener('pointerdown', follow);
    plot.addEventListener('pointerleave', function (event) { if (event.pointerType === 'mouse') { hide(); } });
    plot.addEventListener('blur', hide);
    plot.addEventListener('keydown', function (event) {
      var step = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
      var from = shown === null ? last.at + (step === 1 ? -1 : 1) : shown;
      if (step) { show(from + step); } else if (event.key === 'Home') { show(0); } else if (event.key === 'End') { show(last.at); } else if (event.key === 'Escape' && shown !== null) { hide(); } else { return; }
      event.preventDefault();
      event.stopPropagation();
    });

    paint();
    if (window.ResizeObserver) {
      var wide = plot.clientWidth;
      new ResizeObserver(function () {
        if (plot.clientWidth && plot.clientWidth !== wide) { wide = plot.clientWidth; hide(); paint(); }
      }).observe(plot);
    }

    box.appendChild(table(current, earlier, options.unit, words, lang));
    return true;
  };

  function touch(a, b) {
    var gap = 8;
    return a.x < b.x + b.width + gap && b.x < a.x + a.width + gap && a.y < b.y + b.height && b.y < a.y + a.height;
  }

  /* The same numbers as a table, built when it is opened, with the unit in its caption. It opens at the present week,
     with the weeks before it above; shadows at its edges show that there is more. */
  function table(current, earlier, unit, words, lang) {
    var details = T.make('details', 'numbers'), summary = T.make('summary', null, words.table);
    summary.appendChild(T.icon('chevron'));
    details.appendChild(summary);
    details.addEventListener('toggle', function () {
      if (!details.open || details.children.length > 1) { return; }
      var lines = [current].concat(earlier.slice().reverse()), present = current.points[current.points.length - 1].week;
      var caption = T.make('p', 'numbers-title', unit);
      caption.id = 'numbers-title';
      var box = T.make('div', 'numbers-box'), scroll = T.make('div', 'numbers-scroll');
      scroll.tabIndex = 0;
      scroll.setAttribute('role', 'region');
      scroll.setAttribute('aria-labelledby', caption.id);
      var grid = T.make('table');
      grid.setAttribute('aria-labelledby', caption.id);
      var head = grid.createTHead().insertRow();
      [words.weekHead, words.mondayHead].concat(lines.map(function (line) { return seasonName(line.season); })).forEach(function (name, i) {
        var cell = T.make('th', { 1: 'monday', 2: 'is-now' }[i], name);
        cell.scope = 'col';
        head.appendChild(cell);
      });
      var body = grid.createTBody(), nowRow = null;
      for (var i = 0; i < 53; i++) {
        var week = i < 27 ? 27 + i : i - 26;               /* 27 to 53, then 1 to 26 */
        var found = lines.map(function (line) { return inWeek(line, week); });
        if (!found.some(Boolean)) { continue; }
        var row = body.insertRow();
        var name = T.make('th', null, String(week));
        name.scope = 'row';
        row.appendChild(name);
        /* the Monday of the week in this season; a week 53 that it does not have is there for an earlier one */
        var monday = T.monday(week >= 27 ? current.season : current.season + 1, week);
        row.appendChild(T.make('td', 'monday', week === 53 && place(current.season, 53) === place(current.season, 1) ? '\u2013' : T.date(monday, lang)));
        if (week === present) { nowRow = row; row.setAttribute('aria-current', 'true'); }
        found.forEach(function (p, i) {
          row.appendChild(T.make('td', i === 0 ? 'is-now' : null, p ? T.number(p.value, lang) : '\u2013'));
        });
      }
      scroll.appendChild(grid);
      box.appendChild(scroll);
      details.appendChild(caption);
      details.appendChild(box);

      function edges() {
        box.classList.toggle('more-above', scroll.scrollTop > 2);
        box.classList.toggle('more-below', scroll.scrollHeight - scroll.clientHeight - scroll.scrollTop > 2);
        box.classList.toggle('more-right', scroll.scrollWidth - scroll.clientWidth - scroll.scrollLeft > 2);
      }
      /* below the present week stands the next one, and a half more */
      scroll.scrollTop = nowRow.offsetTop + 2.5 * nowRow.offsetHeight - scroll.clientHeight;
      edges();
      scroll.addEventListener('scroll', edges, { passive: true });
      if (window.ResizeObserver) { new ResizeObserver(edges).observe(scroll); }
      details.scrollIntoView({ block: 'nearest', behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
    });
    return details;
  }
}());
