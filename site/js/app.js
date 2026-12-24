/* The front page. Reads data/latest.json, data/map.json, data/helps.json and, when a sheet is
   opened, data/series.json. DESIGN.md holds the contract of the files. */
(function () {
  'use strict';
  var T = window.Tautisaa;
  var make = T.make;
  var NS = 'http://www.w3.org/2000/svg';

  var TILES = ['flu', 'covid', 'rsv', 'colds'];
  var SIGNS = { norovirus: 'stomach', lyme: 'tick', tbe: 'tick', puumala: 'mouse', pertussis: 'cough' };
  var SYMBOLS = ['01d', '03d', '46', '10', '11'];           /* the Yr symbol of each level */
  var BROWSER_BAR = ['#4daef2', '#a3bfd6', '#4b5f73', '#2b3a4f', '#0b1120'];
  var EDGES = [50, 75, 90, 97];                             /* the lower edges of levels 1 to 4, in weeks of a hundred */
  var OWN_EDGES = { flu: [50, 65, 80, 97] };
  var OLD_DAYS = 10;
  var TOO_OLD_DAYS = 14;                                    /* data older than this are no weather of today */
  var PATIENCE = 20000;                                     /* milliseconds that a file is waited for */
  var SINGLE_CASES = 10;                                    /* an area whose highest week has fewer cases gets the national chart */

  var state = { lang: T.language(), place: 'fi', layer: 'flu' };
  var data = null, map = null, files = {};
  var opener = null, early = null;

  function $(id) { return document.getElementById(id); }
  function words() { return T.words[state.lang]; }
  function has(object, key) { return Object.prototype.hasOwnProperty.call(object || {}, key); }
  function known(level) { return level !== null && level !== undefined; }
  function sky(level) { return known(level) ? 's' + level : 'sf'; }
  function levelWord(level) { return known(level) ? words().levels[level] : words().fog; }
  function lower(text) { return text.charAt(0).toLowerCase() + text.slice(1); }

  /* on a dark sky the set's own dark version, with lighter raindrops */
  function symbolFile(level, onWhite) {
    return 'icons/' + (known(level) && level >= 2 && !onWhite ? 'dark/' : '') + (known(level) ? SYMBOLS[level] : '15') + '.svg';
  }

  function symbol(level, label, onWhite) {
    var image = make('img');
    image.src = symbolFile(level, onWhite);
    image.alt = label || '';
    image.width = image.height = 100;
    image.decoding = 'sync';                                /* no empty disc when the map changes */
    return image;
  }

  function arrow(direction, label, className) {
    return known(direction) ? T.icon('dir' + direction, label, className) : null;
  }

  /* Five steps, filled up to the level, so that the level never hangs on the picture alone. */
  function steps(level) {
    var bar = make('span', 'scale');
    bar.setAttribute('aria-hidden', 'true');
    for (var i = 0; i < 5; i++) { bar.appendChild(make('i', i <= level ? 'on' : '')); }
    return bar;
  }

  /* "Influenssa: kohtalaisesti, nousee nopeasti" */
  function describe(name, level, direction, borrowed) {
    var parts = [lower(levelWord(level))];
    if (known(direction)) { parts.push(words().dirs[direction]); }
    if (borrowed) { parts.push(lower(words().national)); }
    return name.replace(/\u00ad/g, '') + ': ' + parts.join(', ');
  }

  function placeName(id) {
    var found = data.places.filter(function (p) { return p.id === id; })[0];
    return found ? found[state.lang] : id;
  }

  /* Is the figure one for the whole country that stands in for the area? */
  function isBorrowed(place, layer) {
    if (place === 'fi') { return false; }
    var now = data.now[place];
    if (layer !== 'all') { return now[layer].from === 'fi'; }
    var worst = now.overall.worst || [];
    return known(now.overall.level) && worst.length > 0 &&
      worst.every(function (name) { return now[name] && now[name].from === 'fi'; });
  }

  /* The diseases on the highest level: what the big icon is about. None when all is calm. A figure for the whole
     country is named as one, and last, so that its words cannot be read as covering a neighbour. */
  function worstOf(place) {
    var now = data.now[place].overall, w = words();
    var worst = now.level ? now.worst || [] : [];
    var borrowed = worst.filter(function (name) { return isBorrowed(place, name); });
    if (worst.length === TILES.length && !borrowed.length) { return [{ text: w.all }]; }
    return worst.filter(function (name) { return borrowed.indexOf(name) < 0; }).map(function (name) { return { text: w[name] }; })
      .concat(borrowed.map(function (name) { return { text: w.across(w[name]), borrowed: true }; }));
  }

  function paintWorst(parent, place, className, between) {
    var worst = worstOf(place);
    if (!worst.length) { return; }
    var line = make('span', className);
    worst.forEach(function (one, i) {
      if (i) { line.appendChild(make('i', null, between)); }
      var name = make('span', null, one.text);
      if (one.borrowed) { name.appendChild(T.icon('finland', null, 'borrowed-mark')); }
      line.appendChild(name);
    });
    parent.appendChild(line);
  }

  /* "Kymenlaakso, Influenssa, Korona koko Suomessa: paljon, nousee". In calm no disease is named, and a figure
     for the whole country is told at the end. */
  function describeAll(place) {
    var now = data.now[place].overall, worst = worstOf(place);
    var name = [placeName(place)].concat(worst.map(function (one) { return one.text; })).join(', ');
    return describe(name, now.level, now.dir, !worst.length && isBorrowed(place, 'all'));
  }

  /* ---------- Reading the files ---------- */

  function read(file) {
    var limit = new AbortController();
    window.setTimeout(function () { limit.abort(); }, PATIENCE);                    /* does nothing to a file that is here by then */
    return fetch('data/' + file, { cache: 'no-cache', signal: limit.signal }).then(function (answer) {
      if (!answer.ok) { throw new Error(file + ': ' + answer.status); }
      return answer.json();
    });
  }

  /* Each file is asked for once; after a failure the next need asks again. */
  function once(file) {
    if (!files[file]) {
      files[file] = read(file);
      files[file].catch(function () { delete files[file]; });
    }
    return files[file];
  }

  function start() {
    applyWords();
    linkAbout();
    if (window.history.state) { window.history.replaceState(null, ''); }            /* reloaded with a sheet open */
    early = [0, 1, 2, 3, 4, null].map(function (level) { return [symbol(level), symbol(level, '', true)]; });   /* the icons load before the data is here */
    var first = read('latest.json'), drawing = once('map.json');
    once('helps.json');
    first.then(function (answer) {
      if (!answer || !answer.now || !answer.now.fi || !answer.places) { throw new Error('latest.json: not in the agreed form'); }
      if (Date.now() - Date.parse(answer.generated) > TOO_OLD_DAYS * 864e5) {
        message(words().tooOld(T.fullDate(T.day(answer.generated), state.lang)));
        return;
      }
      data = answer;
      var asked = new URLSearchParams(window.location.search).get('alue') || T.store('place');
      state.place = has(data.now, asked) ? asked : 'fi';
      state.layer = firstLayer();
      $('main').hidden = false;
      render();
      drawing.then(function (answer2) { map = answer2; buildMap(); }, function () { $('map-card').hidden = true; });
    }).catch(failed);
  }

  function failed(error) {
    if (window.console) { window.console.warn(error); }
    message(words().failed, words().failedMore);
  }

  /* A card in place of the weather. */
  function message(title, more) {
    var box = $('failed');
    document.body.dataset.sky = 'f';
    document.body.classList.add('is-failed');
    $('main').hidden = true;
    $('foot').hidden = true;
    $('placebar').hidden = true;
    box.textContent = '';
    box.appendChild(symbol(null));
    box.appendChild(make('b', null, title));
    if (more) { box.appendChild(make('p', null, more)); }
    var again = make('button', 'button', words().retry);
    again.type = 'button';
    again.addEventListener('click', function () { window.location.reload(); });
    box.appendChild(again);
    box.hidden = false;
  }

  /* ---------- Words, language, place ---------- */

  function applyWords() {
    var w = words();
    document.documentElement.lang = state.lang;
    document.title = w.title;
    document.querySelectorAll('[data-t]').forEach(function (element) { element.textContent = w[element.dataset.t]; });
    var button = $('language');
    button.textContent = w.language;
    button.lang = state.lang === 'fi' ? 'en' : 'fi';
    button.setAttribute('aria-label', w.languageName);
  }

  /* The address always leads back to the same view. */
  function keep() {
    var asked = new URLSearchParams(window.location.search);
    T.store('lang', state.lang);
    if (state.lang === 'en') { asked.set('lang', 'en'); } else { asked.delete('lang'); }
    if (data) {                                             /* until then the place is only asked for, in the address */
      T.store('place', state.place);
      if (state.place === 'fi') { asked.delete('alue'); } else { asked.set('alue', state.place); }
    }
    var text = asked.toString();
    window.history.replaceState(window.history.state, '', window.location.pathname + (text ? '?' + text : '') + window.location.hash);
    linkAbout();
  }

  /* The view goes along to the About page, and comes back from there. */
  function linkAbout() { $('about').href = 'tietoa.html' + window.location.search; }

  function choosePlace(id) {
    if (!has(data.now, id)) { return; }
    state.place = id;
    keep();
    render();
    $('say').textContent = describeAll(id);
  }

  /* ---------- Painting the page ---------- */

  function render() {
    var now = data.now[state.place];
    var level = now.overall.level;

    document.body.dataset.sky = known(level) ? level : 'f';
    document.querySelector('meta[name="theme-color"]').content = known(level) ? BROWSER_BAR[level] : '#cdd4da';

    paintPicker();

    var icon = $('now-icon');
    icon.textContent = '';
    icon.appendChild(symbol(level));
    var way = $('now-arrow');
    way.textContent = '';
    if (known(now.overall.dir)) { way.appendChild(arrow(now.overall.dir)); }

    var word = $('now-word'), seen = make('span', 'seen');
    word.textContent = '';
    word.appendChild(make('span', 'vh', describeAll(state.place)));
    seen.setAttribute('aria-hidden', 'true');
    paintWorst(seen, state.place, 'worst', ' ');             /* the styles draw a dot on the space */
    seen.appendChild(document.createTextNode(levelWord(level)));
    word.appendChild(seen);

    paintPeople(now.ill20);
    paintTiles(now);
    paintDates(now);
    paintStrip(now.overall.weeks || []);
    if (map) { paintMap(); }
    paintSeason();
    paintQuick();
    paintFoot();
  }

  function paintPicker() {
    var select = $('place');
    select.textContent = '';
    data.places.slice().sort(function (a, b) {
      if (a.id === 'fi' || b.id === 'fi') { return a.id === 'fi' ? -1 : 1; }
      return a[state.lang].localeCompare(b[state.lang], state.lang);
    }).forEach(function (p) {
      var option = make('option', null, p[state.lang]);
      option.value = p.id;
      select.appendChild(option);
    });
    select.value = state.place;
    var name = $('place-name');
    name.textContent = placeName(state.place);
    if (!name.nextElementSibling.classList.contains('line')) { name.after(T.icon('chevron')); }

    var now = data.now[state.place].overall;
    var mini = $('mini');
    mini.textContent = '';
    mini.appendChild(symbol(now.level));
    if (known(now.dir)) { mini.appendChild(arrow(now.dir)); }
  }

  /* The figures, and what they are: people with any respiratory infection, not only with the disease named above them. */
  function paintPeople(ill) {
    var row = $('people'), text = $('people-text'), w = words();
    row.textContent = '';
    text.textContent = '';
    row.hidden = text.hidden = !ill;
    if (!ill) { return; }
    var low = Math.round(ill.low), high = Math.max(Math.round(ill.high), 1);
    for (var i = 0; i < 20; i++) {
      row.appendChild(T.icon('person', null, i < low ? 'ill' : i < high ? 'maybe' : 'well'));
    }
    text.appendChild(make('span', null, w.ill(low === high ? String(high) : low + '\u2013' + high)));
    var borrowed = ill.from === 'fi' && state.place !== 'fi';
    var estimate = make('span', null, borrowed ? w.nationalEstimate : w.estimate);
    if (borrowed) { estimate.appendChild(T.icon('finland', null, 'borrowed-mark')); }
    var what = make('span', 'what');
    what.appendChild(make('span', null, w.illness));
    what.appendChild(document.createTextNode(' '));
    what.appendChild(estimate);
    text.appendChild(what);
  }

  function paintTiles(now) {
    var box = $('tiles');
    box.textContent = '';
    TILES.forEach(function (name) {
      var t = now[name];
      var borrowed = isBorrowed(state.place, name);
      var tile = make('button', 'tile ' + sky(t.level));
      tile.type = 'button';
      tile.dataset.disease = name;
      tile.setAttribute('aria-haspopup', 'dialog');
      tile.setAttribute('aria-label', describe(words()[name], t.level, t.dir, borrowed));
      var icon = make('span', 'tile-icon');
      icon.appendChild(symbol(t.level));
      tile.appendChild(icon);
      var label = make('span', 'tile-name', words()[name]);
      if (borrowed) { label.appendChild(T.icon('finland', null, 'borrowed-mark')); }
      tile.appendChild(label);
      if (known(t.level)) {
        tile.appendChild(steps(t.level));
        var way = make('span', 'tile-arrow');
        way.appendChild(arrow(t.dir) || T.icon('none', null, 'no-way'));
        tile.appendChild(way);
      } else {
        tile.appendChild(make('span', 'no-data', words().noData));
      }
      opens(tile, name);
      box.appendChild(tile);
    });
  }

  function opens(button, name) {
    button.addEventListener('click', function () { openSheet(name, button); });
    ['pointerenter', 'focus'].forEach(function (event) {
      button.addEventListener(event, function () { once('series.json').catch(function () { /* the sheet tells */ }); }, { once: true });
    });
  }

  function paintDates(now) {
    /* the four tiles may rest on different weeks: at Christmas the visits stop at week 51; nothing rests on a tile in fog */
    var used = TILES.filter(function (name) { return known(now[name].level); })
      .map(function (name) { return now[name].week; }).filter(Boolean).sort();
    $('when').textContent = '';
    if (used.length) {
      var first = T.weekOf(used[0]), last = T.weekOf(used[used.length - 1]);
      $('when').textContent = (first.week === last.week ? words().week(last.week) : words().weekSpan(first.week, last.week)) +
        ', ' + T.dates(first.from, last.to, state.lang);
    }

    var today = new Date();
    var midnight = Date.UTC(today.getFullYear(), today.getMonth(), today.getDate());
    var old = Object.keys(words().oldNames).filter(function (name) {
      return data.updated && data.updated[name] && (midnight - T.day(data.updated[name])) / 864e5 > OLD_DAYS;
    }).map(function (name) { return words().oldNames[name] + ' (' + T.date(T.day(data.updated[name]), state.lang) + ')'; });
    var note = $('old');
    note.textContent = '';
    note.hidden = !old.length;
    if (old.length) {
      note.appendChild(T.icon('clock'));
      note.appendChild(make('span', null, words().old(old.join(', '))));
    }
  }

  /* Ten weeks as one sky that changes from left to right. */
  function paintStrip(weeks) {
    var strip = $('strip'), months = $('strip-months');
    strip.textContent = '';
    months.textContent = '';
    document.querySelector('.weeks').hidden = !weeks.length;
    var share = 100 / (weeks.length - 1 + 1.7);                 /* the present week is wider; see .strip in the styles */
    var tops = [], lows = [], before = null;
    weeks.forEach(function (entry, i) {
      var week = T.weekOf(entry.week);
      var item = make('li', sky(entry.level));
      item.appendChild(symbol(entry.level, words().week(week.week) + ': ' + lower(levelWord(entry.level))));
      strip.appendChild(item);
      var style = window.getComputedStyle(item);
      [[tops, '--a'], [lows, '--b']].forEach(function (pair) {
        var colour = style.getPropertyValue(pair[1]);
        var from = i * share, wide = i === weeks.length - 1 ? 1.7 * share : share;
        pair[0].push(colour + ' ' + (from + 0.42 * wide).toFixed(2) + '%', colour + ' ' + (from + 0.58 * wide).toFixed(2) + '%');
      });
      var month = new Date(week.from.getTime() + 3 * 864e5).getUTCMonth();
      if (month !== before && i < weeks.length - 1) {
        var next = weeks[i + 1] && new Date(T.weekOf(weeks[i + 1].week).from.getTime() + 3 * 864e5).getUTCMonth();
        if (i || next === month) {
          var label = make('span', null, words().months[month]);
          label.style.left = i * share + '%';
          months.appendChild(label);
        }
      }
      before = month;
    });
    var present = make('span', 'is-now', words().now);
    present.style.width = 1.7 * share + '%';
    months.appendChild(present);
    thinMonths();
    strip.style.setProperty('--tops', 'linear-gradient(90deg,' + tops.join(',') + ')');
    strip.style.setProperty('--lows', 'linear-gradient(90deg,' + lows.join(',') + ')');
  }

  /* With large text the names of the months may touch: the later one stays. */
  function thinMonths() {
    var names = Array.prototype.slice.call($('strip-months').children).reverse(), edge = Infinity;
    names.forEach(function (name) {
      name.hidden = false;
      var range = document.createRange();
      range.selectNodeContents(name);
      var box = range.getBoundingClientRect();
      if (box.right + 4 > edge) { name.hidden = true; } else { edge = box.left; }
    });
  }

  /* ---------- Map ---------- */

  /* The map opens on the disease that is measured area by area and is highest in the whole country. */
  function firstLayer() {
    return ['flu', 'rsv', 'colds'].reduce(function (best, name) {
      var one = data.now.fi[name].level, other = data.now.fi[best].level;
      return known(one) && (!known(other) || one > other) ? name : best;
    });
  }

  function draw(parent, tag, attributes) {
    var element = document.createElementNS(NS, tag);
    Object.keys(attributes).forEach(function (key) { element.setAttribute(key, attributes[key]); });
    parent.appendChild(element);
    return element;
  }

  function buildMap() {
    var box = $('map');
    box.textContent = '';
    var frame = map.inset.frame;
    var svg = draw(box, 'svg', { viewBox: '0 0 ' + map.size.join(' '), 'aria-hidden': 'true', focusable: 'false' });
    var land = draw(svg, 'g', { 'class': 'land' });
    map.areas.forEach(function (area) { draw(land, 'path', { d: area.d, 'data-place': area.id }); });
    draw(land, 'path', { d: '', 'class': 'chosen-line' });

    var clip = draw(draw(svg, 'defs', {}), 'clipPath', { id: 'inset-clip' });
    var shape = { x: frame[0], y: frame[1], width: frame[2], height: frame[3], rx: 44 };
    draw(clip, 'rect', shape);
    var inset = draw(svg, 'g', { 'clip-path': 'url(#inset-clip)' });
    draw(inset, 'rect', shape).setAttribute('class', 'inset-sea');
    draw(inset, 'path', { d: map.inset.around, 'class': 'inset-around' });
    var near = draw(inset, 'g', { 'class': 'land' });
    map.inset.areas.forEach(function (area) { draw(near, 'path', { d: area.d, 'data-place': area.id }); });
    draw(near, 'path', { d: '', 'class': 'chosen-line' });
    map.inset.areas.forEach(function (area) {
      if (area.from) { draw(inset, 'path', { d: 'M' + area.from.join(' ') + 'L' + area.x + ' ' + area.y, 'class': 'inset-line', 'data-line': area.id }); }
    });
    draw(svg, 'rect', shape).setAttribute('class', 'inset-frame');
    box.appendChild(make('p', 'reading')).setAttribute('aria-hidden', 'true');

    /* from north to south, so that the reading order makes sense */
    map.areas.concat(map.inset.areas).filter(function (area) { return area.x !== undefined; })
      .sort(function (a, b) { return a.y - b.y; })
      .forEach(function (area) {
        var pin = make('button', 'pin');
        pin.type = 'button';
        pin.dataset.place = area.id;
        pin.style.left = area.x / map.size[0] * 100 + '%';
        pin.style.top = area.y / map.size[1] * 100 + '%';
        box.appendChild(pin);
      });
    paintMap();
  }

  /* On the map of one disease an area without a measurement of its own has no icon, only a faint fill. */
  function notMeasured(id) { return state.layer !== 'all' && isBorrowed(id, state.layer); }

  function paintMap() {
    var box = $('map');
    var pins = box.querySelectorAll('.pin');
    pins.forEach(function (pin) {
      var id = pin.dataset.place;
      var now = data.now[id];
      var line = box.querySelector('[data-line="' + id + '"]');
      pin.hidden = !now || notMeasured(id);
      if (line) { line.setAttribute('visibility', pin.hidden ? 'hidden' : 'visible'); }
      if (pin.hidden) { return; }
      var t = state.layer === 'all' ? now.overall : now[state.layer];
      var borrowed = isBorrowed(id, state.layer);
      var chosen = id === state.place;
      pin.className = 'pin ' + sky(t.level) + (borrowed ? ' borrowed' : '');
      pin.setAttribute('aria-label', state.layer === 'all' ? describeAll(id) : describe(placeName(id), t.level, t.dir));
      pin.setAttribute('aria-pressed', String(chosen));
      pin.tabIndex = chosen ? 0 : -1;
      pin.textContent = '';
      pin.appendChild(symbol(t.level, '', borrowed));
    });
    paintReading();
    var seen = box.querySelectorAll('.pin:not([hidden])');
    if (!box.querySelector('.pin[tabindex="0"]:not([hidden])') && seen.length) { seen[0].tabIndex = 0; }
    box.querySelectorAll('path[data-place]').forEach(function (path) {
      var id = path.dataset.place;
      path.setAttribute('class', (id === state.place ? 'on ' : '') + (has(data.now, id) && notMeasured(id) ? 'faint' : ''));
    });
    box.querySelectorAll('.chosen-line').forEach(function (line) {
      var path = line.parentNode.querySelector('path.on');
      line.setAttribute('d', path ? path.getAttribute('d') : '');
    });
    paintLayers();
    paintKey();
  }

  /* The chosen area in the chosen layer, written in the empty corner of the map. */
  function paintReading() {
    var box = $('map').querySelector('.reading');
    var now = data.now[state.place];
    var t = state.layer === 'all' ? now.overall : now[state.layer];
    box.textContent = '';
    box.appendChild(make('b', null, placeName(state.place)));
    var line = make('span', 'level', levelWord(t.level));
    if (known(t.dir)) { line.appendChild(arrow(t.dir)); }
    box.appendChild(line);
    if (state.layer === 'all') { paintWorst(box, state.place, 'names', ', '); }
    if (notMeasured(state.place)) {
      var note = make('span', 'whole');
      note.appendChild(T.icon('finland', null, 'borrowed-mark'));
      note.appendChild(document.createTextNode(words().national));
      box.appendChild(note);
    }
  }

  function paintLayers() {
    var box = $('layers');
    if (box.dataset.lang === state.lang) { return; }
    box.dataset.lang = state.lang;
    box.querySelectorAll('label').forEach(function (label) { label.remove(); });
    TILES.concat('all').forEach(function (name) {
      var label = make('label');
      var input = make('input');
      input.type = 'radio';
      input.name = 'layer';
      input.value = name;
      input.checked = state.layer === name;
      input.addEventListener('change', function () {
        var now = data.now[state.place];
        var t = name === 'all' ? now.overall : now[name];
        state.layer = name;
        paintMap();
        $('say').textContent = words()[name] + '. ' + describe(placeName(state.place), t.level, t.dir, isBorrowed(state.place, name));
      });
      label.appendChild(input);
      label.appendChild(make('span', null, words()[name]));
      box.appendChild(label);
    });
  }

  function paintKey() {
    var box = $('map-key'), w = words();
    box.textContent = '';
    var row = make('span', 'steps');
    for (var i = 0; i < 5; i++) {
      var step = make('span', 'step s' + i);
      step.appendChild(symbol(i));
      step.title = w.levels[i];
      row.appendChild(step);
    }
    row.setAttribute('aria-hidden', 'true');
    box.appendChild(row);
    var ends = make('span', 'ends');
    ends.appendChild(make('span', null, w.levels[0]));
    ends.appendChild(make('span', null, w.levels[4]));
    box.appendChild(ends);
    var hollow = box.parentNode.querySelector('.pin.borrowed:not([hidden])');
    if (hollow || box.parentNode.querySelector('.land .faint')) {
      var note = make('span', 'borrowed-key');
      note.appendChild(make('i', hollow ? 'borrowed-disc' : 'faint-key'));
      note.appendChild(T.icon('finland', null, 'borrowed-mark'));
      note.appendChild(make('span', null, w.national));
      box.appendChild(note);
    }
  }

  /* A tap goes to the nearest icon, or to the area under the finger. */
  function placeUnder(event) {
    var box = $('map').getBoundingClientRect();
    var nearest = null, distance = Infinity;
    $('map').querySelectorAll('.pin:not([hidden])').forEach(function (pin) {
      var x = box.left + box.width * parseFloat(pin.style.left) / 100, y = box.top + box.height * parseFloat(pin.style.top) / 100;
      var d = Math.hypot(event.clientX - x, event.clientY - y);
      if (d < distance) { distance = d; nearest = pin.dataset.place; }
    });
    var path = event.target.closest('path[data-place]');
    if (distance <= 24 || !path) { return distance <= 44 ? nearest : null; }
    return path.dataset.place;
  }

  function onMapClick(event) {
    var pin = event.target.closest('.pin');
    var id = event.detail === 0 && pin ? pin.dataset.place : placeUnder(event);
    if (!id) { return; }
    choosePlace(id === state.place ? 'fi' : id);
    var chosen = $('map').querySelector('.pin[data-place="' + id + '"]');
    if (pin && chosen) { chosen.focus({ preventScroll: true }); }
  }

  /* The arrow keys move to the next icon in that direction; Enter chooses it. */
  function onMapKey(event) {
    var way = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[event.key];
    var from = event.target.closest('.pin');
    if (!way || !from) { return; }
    event.preventDefault();
    var here = from.getBoundingClientRect(), best = null, least = Infinity;
    $('map').querySelectorAll('.pin:not([hidden])').forEach(function (pin) {
      if (pin === from) { return; }
      var there = pin.getBoundingClientRect();
      var dx = there.left - here.left, dy = there.top - here.top;
      var along = dx * way[0] + dy * way[1], aside = Math.abs(dx * way[1]) + Math.abs(dy * way[0]);
      if (along <= 4) { return; }
      var cost = along + 2.2 * aside;
      if (cost < least) { least = cost; best = pin; }
    });
    if (best) {
      from.tabIndex = -1;
      best.tabIndex = 0;
      best.focus();
    }
  }

  /* ---------- In season, quick tests, foot ---------- */

  function seasonTile(place, name) {
    var own = data.season && data.season[place] && data.season[place][name];
    var national = data.season && data.season.fi && data.season.fi[name];
    return own ? { t: own, borrowed: false } : national ? { t: national, borrowed: place !== 'fi' } : null;
  }

  function paintSeason() {
    var list = $('season-list');
    list.textContent = '';
    var shown = ((data.season && data.season.show) || []).filter(function (name) { return seasonTile(state.place, name) && words()[name]; });
    $('season').hidden = !shown.length;
    shown.forEach(function (name) {
      var found = seasonTile(state.place, name), t = found.t;
      var item = make('button', 'season-item');
      item.type = 'button';
      item.dataset.disease = name;
      item.setAttribute('aria-haspopup', 'dialog');
      item.setAttribute('aria-label', describe(words()[name], t.level, t.dir, found.borrowed));
      var disc = make('span', 'disc ' + sky(t.level));
      disc.appendChild(symbol(t.level));
      item.appendChild(disc);
      item.appendChild(T.icon(SIGNS[name] || 'cough', null, 'sign'));
      var label = make('span', 'season-name');
      label.appendChild(make('span', null, words()[name]));
      if (found.borrowed) { label.appendChild(T.icon('finland', null, 'borrowed-mark')); }
      var text = make('span', 'season-text');
      text.appendChild(label);
      text.appendChild(known(t.level) ? steps(t.level) : make('span', 'no-data', words().noData));
      item.appendChild(text);
      if (known(t.level)) { item.appendChild(arrow(t.dir, null, 'way') || T.icon('none', null, 'way no-way')); }
      opens(item, name);
      list.appendChild(item);
    });
  }

  function paintQuick() {
    var weeks = (data.maripoc && data.maripoc.weeks) || [];
    var latest = weeks[weeks.length - 1];
    var card = $('quick'), box = $('quick-bar');
    card.hidden = !latest || !latest.share;
    box.textContent = '';
    if (card.hidden) { return; }
    var share = latest.share;
    var parts = [['flu', (share.flu_a || 0) + (share.flu_b || 0)], ['covid', share.covid || 0], ['rsv', share.rsv || 0], ['other', share.other || 0]];
    var bar = make('div', 'parts');
    bar.setAttribute('aria-hidden', 'true');
    var key = make('ul', 'parts-key');
    parts.forEach(function (part) {
      if (!part[1]) { return; }
      var piece = make('span', 'part v-' + part[0]);
      piece.style.flex = part[1] + ' 1 0';
      bar.appendChild(piece);
      var item = make('li');
      item.appendChild(make('i', 'v-' + part[0]));
      item.appendChild(make('span', null, words()[part[0]]));
      item.appendChild(make('b', null, Math.round(part[1] * 100) + (state.lang === 'fi' ? '\u00a0%' : '%')));
      key.appendChild(item);
    });
    box.appendChild(bar);
    box.appendChild(key);
  }

  function paintFoot() {
    var foot = $('foot'), w = words();
    foot.textContent = '';
    foot.hidden = false;
    var list = make('ul');
    ['lab', 'visits', 'wastewater', 'maripoc'].forEach(function (key) {
      var source = T.sources[key];
      var updated = data.updated && data.updated[source.updated];
      if (!updated) { return; }
      list.appendChild(make('li', null, w[source.name] + ' ' + T.date(T.day(updated), state.lang)));
    });
    list.appendChild(make('li', null, w.symbols));
    foot.appendChild(list);
  }

  /* ---------- The sheet ---------- */

  function sentence(name, t, national) {
    var w = words();
    if (!known(t.level)) { return w.unknown; }
    var year = T.since[name] || T.sinceDefault;
    /* with a handful of cases the level is held down, and a share of weeks would say more than the data do */
    var counted = name !== 'covid' && name !== 'colds';
    var held = (OWN_EDGES[name] || EDGES).filter(function (edge) { return t.pct >= edge; }).length > t.level && !(t.cases >= 10);
    if (counted && t.cases === 0 && t.pct === 0) { return w.none; }
    if (counted && (held || (known(t.cases) && t.cases < 3))) { return w.few; }
    /* An area is compared with the weeks of the whole country: the sentence says so, and a record of the area
       need not be the highest in its own chart. */
    if (t.record && national) { return w.record(year); }
    var weeks = Math.min(99, Math.floor(t.pct));
    return weeks > 0 ? w.calmer(weeks, year, !national) : w.least(year, !national);
  }

  function openSheet(name, from) {
    var sheet = $('sheet'), w = words();
    var tile = TILES.indexOf(name) >= 0;
    var found = tile ? { t: data.now[state.place][name], borrowed: isBorrowed(state.place, name) } : seasonTile(state.place, name);
    if (!found) { return; }
    var t = found.t;
    opener = from;
    sheet.textContent = '';

    var head = make('div', 'sheet-head ' + sky(t.level));
    head.appendChild(symbol(t.level));
    var names = make('div', 'sheet-names');
    var title = make('h2', 'sheet-title', w[name]);
    title.id = 'sheet-title';
    names.appendChild(title);
    var level = make('p', 'sheet-level', levelWord(t.level));
    if (known(t.dir)) { level.appendChild(arrow(t.dir, w.dirs[t.dir])); }
    names.appendChild(level);
    head.appendChild(names);
    var close = make('button', 'sheet-close');
    close.type = 'button';
    close.setAttribute('aria-label', w.close);
    close.appendChild(T.icon('close'));
    close.addEventListener('click', closeSheet);
    head.appendChild(close);
    sheet.appendChild(head);

    var body = make('div', 'sheet-body');
    sheet.appendChild(body);
    body.appendChild(make('p', 'sentence', sentence(name, t, found.borrowed || state.place === 'fi')));
    if (found.borrowed) { body.appendChild(nationalNote()); }

    var chart = make('div', 'chart-place');
    body.appendChild(chart);
    var figures = make('dl', 'figures');
    body.appendChild(figures);
    var basis = tile ? t.basis : 'lab';
    if (tile) { paintFigures(figures, t, basis); }

    var sources = sourceLine(basis);
    body.appendChild(sources);

    sheet.showModal();
    document.documentElement.classList.add('locked');
    window.history.pushState({ sheet: name }, '');
    sheet.scrollTop = 0;

    /* the sheet opens at once; the list joins it as soon as its file is here */
    once('helps.json').then(function (all) {
      var help = all && all[name];
      if (!help) { return; }
      if (help.items && help.items.length) { sources.before(helpPart(help)); }
      ((help.sources && help.sources[state.lang]) || []).forEach(function (one, i) {
        if (/^https:\/\//.test(one.url)) { sources.appendChild(outside(one.url, (i ? '' : w.helps + ': ') + one.name)); }
      });
    }, function () { /* the sheet does without */ });

    once('series.json').then(function (all) {
      if (!sheet.open || !chart.isConnected) { return; }
      var places = all[name] || {};
      var own = found.borrowed || onlySingleCases(places[state.place], basis) ? null : places[state.place];
      var seasons = own || places.fi;
      if (!seasons) { return; }
      if (!own && !found.borrowed) { chart.appendChild(nationalNote()); }
      var title2 = { lab: w.chartCases, visits: w.chartVisits, wastewater: w.chartRna }[basis];
      var drawn = own ? t : tile ? data.now.fi[name] : data.season.fi[name];         /* whose line it is, and so whose steps */
      T.chart(chart, seasons, {
        lang: state.lang, title: title2, edges: drawn.edges, fog: !known(drawn.level),
        symbols: SYMBOLS.map(function (one, level) { return symbolFile(level, true); })
      });
      /* the area's own figure, also under the chart of the whole country; none in fog */
      if (!tile && known(t.level)) { seasonalFigures(figures, found.borrowed ? seasons : places[state.place] || seasons); }
    }).catch(function () {
      if (chart.isConnected) { chart.appendChild(make('p', 'chart-title', w.chartFailed)); }
    });
  }

  function nationalNote() {
    var note = make('p', 'borrowed-note');
    note.appendChild(T.icon('finland', null, 'borrowed-mark'));
    note.appendChild(make('span', null, words().national));
    return note;
  }

  /* A line that jumps between no case and two is no curve. */
  function onlySingleCases(seasons, basis) {
    if (!seasons || basis !== 'lab' || state.place === 'fi') { return false; }
    var people = data.places.filter(function (p) { return p.id === state.place; })[0].pop;
    var highest = 0;
    Object.keys(seasons).forEach(function (year) {
      seasons[year].forEach(function (pair) { highest = Math.max(highest, pair[1] || 0); });
    });
    return Math.round(highest * people / 100000) < SINGLE_CASES;
  }

  function figure(list, value, label) {
    if (!value) { return; }
    var pair = make('div');
    pair.appendChild(make('dt', null, label));
    pair.appendChild(make('dd', null, value));
    list.appendChild(pair);
  }

  function weekLine(list, week, from, to) {
    if (list.children.length) { list.before(make('p', 'figures-week', words().week(week) + ', ' + T.dates(from, to, state.lang))); }
  }

  function paintFigures(list, t, basis) {
    var w = words();
    if (basis === 'wastewater') {
      figure(list, T.number(t.rna, state.lang, 0), w.rna);
    } else {
      figure(list, T.number(t.cases, state.lang, 0), (basis === 'visits' ? w.visits : w.cases)(t.cases));
      figure(list, T.number(t.per100k, state.lang), w.per);
    }
    if (t.week) {
      var week = T.weekOf(t.week);
      weekLine(list, week.week, week.from, week.to);
    }
  }

  function seasonalFigures(list, seasons) {
    var year = Math.max.apply(null, Object.keys(seasons).map(Number));
    var pairs = seasons[year];
    var latest = pairs && pairs[pairs.length - 1];
    if (!latest) { return; }
    var monday = T.monday(latest[0] >= 27 ? year : year + 1, latest[0]);
    figure(list, T.number(latest[1], state.lang), words().per);
    weekLine(list, latest[0], monday, new Date(monday.getTime() + 6 * 864e5));
  }

  function helpPart(help) {
    var part = make('section');
    part.appendChild(make('h3', null, words().helps));
    var list = make('ul', 'help-list');
    help.items.forEach(function (entry) {
      var item = make('li');
      var tile = make('span');
      if (T.hasIcon(entry.icon)) { tile.appendChild(T.icon(entry.icon)); }
      item.appendChild(tile);
      item.appendChild(document.createTextNode(entry[state.lang] || entry.fi || ''));
      list.appendChild(item);
    });
    part.appendChild(list);
    return part;
  }

  function outside(url, text) {
    var link = make('a', null, text);
    link.href = url;
    link.rel = 'noopener noreferrer';
    link.appendChild(T.icon('link'));
    return link;
  }

  function sourceLine(basis) {
    var line = make('p', 'source');
    var source = T.sources[basis];
    var updated = data.updated && data.updated[source.updated];
    line.appendChild(outside(source[state.lang], words()[source.name] + (updated ? ' ' + T.date(T.day(updated), state.lang) : '')));
    return line;
  }

  function closeSheet() {
    if (window.history.state && window.history.state.sheet) { window.history.back(); } else { shut(); }
  }

  function shut() {
    if ($('sheet').open) { $('sheet').close(); }
  }

  function closed() {
    document.documentElement.classList.remove('locked');
    if (opener && opener.isConnected) { opener.focus({ preventScroll: true }); }
    opener = null;
    if (window.history.state && window.history.state.sheet) { window.history.back(); }
  }

  /* ---------- Events ---------- */

  $('place').addEventListener('change', function (event) { choosePlace(event.target.value); });
  $('language').addEventListener('click', function () {
    state.lang = state.lang === 'fi' ? 'en' : 'fi';
    keep();
    applyWords();
    if (data) { render(); }
  });
  $('map').addEventListener('click', onMapClick);
  $('map').addEventListener('keydown', onMapKey);
  $('sheet').addEventListener('close', closed);
  $('sheet').addEventListener('cancel', function (event) { event.preventDefault(); closeSheet(); });
  $('sheet').addEventListener('click', function (event) { if (event.target === event.currentTarget) { closeSheet(); } });
  window.addEventListener('popstate', shut);

  function measureSky() {
    var now = $('now').getBoundingClientRect();
    if (now.height) { document.body.style.setProperty('--sky-height', Math.round(now.bottom + window.scrollY) + 'px'); }
  }
  if (window.ResizeObserver) {
    new ResizeObserver(measureSky).observe($('now'));
    new ResizeObserver(thinMonths).observe($('strip-months'));
  }
  window.addEventListener('resize', measureSky);

  if (window.IntersectionObserver) {
    new IntersectionObserver(function (seen) { $('placebar').classList.toggle('stuck', !seen[0].isIntersecting); })
      .observe(document.querySelector('.top'));
    new IntersectionObserver(function (seen) { $('placebar').classList.toggle('passed', !seen[0].isIntersecting && seen[0].boundingClientRect.top < 60); },
      { rootMargin: '-64px 0px 0px 0px' }).observe(document.querySelector('.now-picture'));
  }

  start();
}());
