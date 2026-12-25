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
  /* From how old on a source is named as old. The newest sample of wastewater is often 11 to 14 days old when the next
     report comes, so its limit is later. */
  var OLD_DAYS = 10, OLD_SAMPLE_DAYS = 14;
  var TOO_OLD_DAYS = 14;                                    /* data older than this are no weather of today */
  var PATIENCE = 20000;                                     /* milliseconds that a file is waited for */
  var SINGLE_CASES = 10;                                    /* an area whose highest week has fewer cases gets the national chart */

  var state = { lang: T.language(), place: 'fi', layer: 'flu', week: null };
  var data = null, map = null, files = {};
  var opener = null, early = null;

  function $(id) { return document.getElementById(id); }
  function words() { return T.words[state.lang]; }
  function has(object, key) { return Object.prototype.hasOwnProperty.call(object || {}, key); }
  function known(level) { return level !== null && level !== undefined; }
  function sky(level) { return known(level) ? 's' + level : 'sf'; }
  function levelWord(level) { return known(level) ? words().levels[level] : words().fog; }
  function lower(text) { return /^[A-Z]{2}/.test(text) ? text : text.charAt(0).toLowerCase() + text.slice(1); }      /* RSV stays */
  function upper(text) { return text.charAt(0).toUpperCase() + text.slice(1); }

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

  /* An arrow with its words, or for no change the word alone: an arrow to the side was taken for "open this", and a
     bare arrow read as if a word were missing. A dash when there is nothing recent to compare with. */
  function way(direction) {
    var box = make('span', 'way');
    if (direction === 0) { box.textContent = words().dirs[0]; } else {
      box.appendChild(known(direction) ? T.icon('dir' + direction) : T.icon('none', null, 'no-way'));
      if (known(direction)) { box.appendChild(make('span', 'way-words' + (Math.abs(direction) === 2 ? ' fast' : ''), words().dirs[direction])); }
    }
    return box;
  }

  /* The level as a word with its arrow: "Paljon" and an arrow, or "Vähän, ennallaan". */
  function levelLine(tag, className, text, direction) {
    var line = make(tag, className, text + (direction === 0 ? ', ' + words().dirs[0] : ''));
    if (direction) { line.appendChild(T.icon('dir' + direction)); }
    return line;
  }

  /* The one sign for everything that opens. */
  function opensSign() { return T.icon('chevron', null, 'opens'); }

  /* "Influenssa: kohtalaisesti, nousee nopeasti"; a figure for the whole country: "Korona, koko Suomi: paljon, nousee" */
  function describe(name, level, direction, borrowed) {
    return name.replace(/\u00ad/g, '') + (borrowed ? ', ' + words().whole : '') + ': ' + lower(levelWord(level)) +
      (known(direction) ? ', ' + words().dirs[direction] : '');
  }

  function placeName(id) {
    var found = data.places.filter(function (p) { return p.id === id; })[0];
    return found ? found[state.lang] : id;
  }

  /* Is the figure one for the whole country that stands in for the area? */
  function isBorrowed(place, name) { return place !== 'fi' && data.now[place][name].from === 'fi'; }

  /* The diseases as words. A figure for the whole country is named as one, and last, so that its words cannot
     be read as covering a neighbour. */
  function nameAll(place, names) {
    var w = words();
    function borrowed(name) { return isBorrowed(place, name); }
    return names.filter(function (name) { return !borrowed(name); }).map(function (name) { return w[name]; })
      .concat(names.filter(borrowed).map(function (name) { return w.across(w[name]); }));
  }

  /* The tiles that the big picture is about, as in rules.overall: the area's own, or the national ones where it has no
     level of its own at all. */
  function counted(place) {
    var now = data.now[place];
    function from(lent) { return TILES.filter(function (name) { return isBorrowed(place, name) === lent; }); }
    function measured(names) { return names.some(function (name) { return known(now[name].level); }); }
    return [from(false), from(true)].filter(measured)[0] || TILES;
  }

  /* What the area does not measure and the whole country has more of: [level, "Korona koko Suomessa: harvinaisen paljon"]. */
  function higherElsewhere(place) {
    var now = data.now[place], w = words();
    return TILES.filter(function (name) { return isBorrowed(place, name) && known(now.overall.level) && now[name].level > now.overall.level; })
      .map(function (name) { return [now[name].level, w.across(w[name]) + ': ' + lower(levelWord(now[name].level))]; });
  }

  /* The diseases on the highest level: what the big icon is about. None when all is calm. */
  function worstOf(place) {
    var now = data.now[place].overall, names = now.worst || [];
    if (!now.level) { return []; }
    var all = names.length === TILES.length && !names.some(function (name) { return isBorrowed(place, name); });
    return all ? [words().all] : nameAll(place, names);
  }

  /* "Kymenlaakso, Influenssa, Korona koko Suomessa: paljon, nousee". In calm no disease is named, and a figure
     for the whole country is told at the end. */
  function describeAll(place) {
    var now = data.now[place].overall, worst = worstOf(place), all = now.worst || [];
    var borrowed = !worst.length && all.length > 0 && all.every(function (name) { return isBorrowed(place, name); });
    return [describe([placeName(place)].concat(worst).join(', '), now.level, now.dir) + (borrowed ? ', ' + words().whole : '')]
      .concat(higherElsewhere(place).map(function (one) { return one[1]; })).join('. ');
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
    /* the arrow with its words, as on the tiles */
    var sign = $('now-arrow'), direction = now.overall.dir;
    sign.textContent = '';
    if (known(direction)) {
      if (direction) { sign.appendChild(T.icon('dir' + direction)); }
      sign.appendChild(make('span', null, words().dirs[direction]));
    }

    var word = $('now-word'), seen = make('span', 'seen'), worst = worstOf(state.place);
    word.textContent = '';
    word.appendChild(make('span', 'vh', describeAll(state.place)));
    seen.setAttribute('aria-hidden', 'true');
    if (worst.length) {
      var line = make('span', 'worst');
      worst.forEach(function (name, i) {
        if (i) { line.appendChild(make('i', null, ' ')); }       /* the styles draw a dot on the space */
        line.appendChild(make('span', null, name));
      });
      seen.appendChild(line);
    }
    seen.appendChild(document.createTextNode(levelWord(level)));
    higherElsewhere(state.place).forEach(function (one) {
      var more = seen.appendChild(make('span', 'more'));
      more.appendChild(symbol(one[0]));
      more.appendChild(make('span', null, one[1]));
    });
    word.appendChild(seen);

    paintTiles(now);
    paintDates(now);
    paintSeason();
    paintIll(now.ill20);
    paintStrip(now.overall.weeks || []);
    if (map) { paintMap(); }
    paintFoot();
  }

  function paintPicker() {
    var select = $('place');
    select.textContent = '';
    data.places.slice().sort(function (a, b) {
      if (a.id === 'fi' || b.id === 'fi') { return a.id === 'fi' ? -1 : 1; }
      return a[state.lang].localeCompare(b[state.lang], state.lang);
    }).forEach(function (p) {
      var towns = T.towns(p.id, state.lang);
      var option = make('option', null, p[state.lang] + (towns.length ? ' (' + towns.join(', ') + ')' : ''));
      option.value = p.id;
      select.appendChild(option);
    });
    select.value = state.place;
    var name = $('place-name');
    name.textContent = placeName(state.place);
    if (!name.nextElementSibling.classList.contains('line')) { name.after(T.icon('chevron')); }
  }

  /* How many of 20 people have any respiratory infection, and with what. A card of its own: under the name of a
     disease the row was taken for people with that disease. It holds whichever of its two pieces has data. */
  function paintIll(ill) {
    paintPeople(ill);
    paintQuick();
    var card = $('people-card'), first = $('ill').hidden ? 'quick' : 'people';
    card.hidden = $('ill').hidden && $('quick').hidden;
    card.setAttribute('aria-labelledby', first + '-title');
  }

  /* The estimate is for the whole country, chosen or standing in for an area. */
  function ofAll(ill) { return ill.from === 'fi' || state.place === 'fi'; }

  function paintPeople(ill) {
    var row = $('people'), title = $('people-title'), w = words();
    $('ill').hidden = !ill;
    if (!ill) { return; }
    var low = Math.round(ill.low), high = Math.max(Math.round(ill.high), 1);
    var said = w.ill(low === high ? String(high) : low + '\u2013' + high);
    title.textContent = '';
    title.appendChild(make('b', null, said[0]));
    title.appendChild(document.createTextNode(' ' + said[1]));
    row.textContent = '';
    for (var i = 0; i < 20; i++) {
      row.appendChild(T.icon('person', null, i < low ? 'ill' : i < high ? 'maybe' : 'well'));
    }
    $('people-text').textContent = w.illness(ofAll(ill) ? '' : placeName(state.place));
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
      tile.appendChild(make('span', 'tile-name', words()[name]));
      if (borrowed) { tile.appendChild(make('span', 'whole', words().whole)); }
      if (known(t.level)) {
        tile.appendChild(make('span', 'tile-level', levelWord(t.level)));
        tile.appendChild(way(t.dir));
      } else {
        tile.appendChild(make('span', 'no-data', words().noData));
      }
      tile.appendChild(opensSign());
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
      $('when').textContent = words().against((first.week === last.week ? words().week(last.week) : words().weekSpan(first.week, last.week)) +
        ' (' + T.dates(first.from, last.to, state.lang) + ')');
    }

    var today = new Date();
    var midnight = Date.UTC(today.getFullYear(), today.getMonth(), today.getDate());
    var old = Object.keys(words().oldNames).filter(function (name) {
      return data.updated && data.updated[name] &&
        (midnight - T.day(data.updated[name])) / 864e5 > (name === 'wastewater' ? OLD_SAMPLE_DAYS : OLD_DAYS);
    }).map(function (name) { return words().oldNames[name] + ' (' + T.date(T.day(data.updated[name]), state.lang) + ')'; });
    var note = $('old');
    note.textContent = '';
    note.hidden = !old.length;
    if (old.length) {
      note.appendChild(T.icon('clock'));
      note.appendChild(make('span', null, words().old(old.join(', '))));
    }
  }

  /* The level of a disease in a week of the strip. It stands until its next one, as it does in the icon of the week,
     for a source may be a week behind; but not for more than three weeks, the longest holiday of the health centres. */
  function levelIn(tile, week) {
    var last = (tile.weeks || []).filter(function (one) { return one.week <= week; }).pop();
    return last && T.weekOf(week).from - T.weekOf(last.week).from <= 21 * 864e5 ? last.level : null;
  }

  /* What a week of the strip answers: its dates, and the worst diseases with their level. */
  function tellWeek(entry) {
    var now = data.now[state.place], week = T.weekOf(entry.week), level = levelWord(entry.level);
    var names = known(entry.level) ? nameAll(state.place, counted(state.place).filter(function (name) {
      return levelIn(now[name], entry.week) === entry.level;
    })) : [];
    return {
      dates: T.dates(week.from, week.to, state.lang),
      text: names.length ? names.map(function (name, i) { return i ? lower(name) : name; }).join(', ') + ': ' + lower(level).replace(' ', '\u00a0') : level
    };
  }

  /* The chosen week and the line about it. Until another is tapped it is the present one, so that the line stands
     there at once and shows what a tap gives. The Tab key stops at the strip once. */
  function paintWeek() {
    var line = $('strip-week'), buttons = Array.prototype.slice.call($('strip').querySelectorAll('button'));
    var chosen = buttons.filter(function (button) { return button.dataset.week === state.week; })[0] || buttons[buttons.length - 1];
    buttons.forEach(function (button) {
      button.setAttribute('aria-pressed', String(button === chosen));
      button.tabIndex = button === chosen ? 0 : -1;
    });
    line.hidden = !chosen;
    line.textContent = '';
    if (!chosen) { return; }
    var said = tellWeek(data.now[state.place].overall.weeks.filter(function (one) { return one.week === chosen.dataset.week; })[0]);
    line.appendChild(make('b', null, said.dates));
    line.appendChild(document.createTextNode(' ' + said.text));
  }

  function onStripClick(event) {
    var button = event.target.closest('button');
    if (!button) { return; }
    state.week = button.dataset.week;
    paintWeek();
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
      var item = make('li', sky(entry.level)), button = make('button'), said = tellWeek(entry);
      button.type = 'button';
      button.dataset.week = entry.week;
      button.setAttribute('aria-label', words().week(week.week) + ', ' + said.dates + ' ' + said.text);
      button.appendChild(symbol(entry.level));
      item.appendChild(button);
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
          var label = make('span', i ? 'begins' : 'first', words().months[month]);
          label.style.left = i * share + '%';
          months.appendChild(label);
        }
        if (i) { months.appendChild(make('i', 'tick')).style.left = i * share + '%'; }     /* a month begins here */
      }
      before = month;
    });
    var present = make('span', 'is-now', words().now);
    present.style.width = 1.7 * share + '%';
    months.appendChild(present);
    thinMonths();
    strip.style.setProperty('--tops', 'linear-gradient(90deg,' + tops.join(',') + ')');
    strip.style.setProperty('--lows', 'linear-gradient(90deg,' + lows.join(',') + ')');
    paintWeek();
  }

  /* With large text the names of the months may touch: the later one stays. */
  function thinMonths() {
    var names = Array.prototype.slice.call($('strip-months').querySelectorAll('span')).reverse(), edge = Infinity;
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
    var frame = map.inset.frame, region = map.inset.region;
    var svg = draw(box, 'svg', { viewBox: '0 0 ' + map.size.join(' '), 'aria-hidden': 'true', focusable: 'false' });
    var land = draw(svg, 'g', { 'class': 'land' });
    map.areas.forEach(function (area) { draw(land, 'path', { d: area.d, 'data-place': area.id }); });
    draw(land, 'path', { d: '', 'class': 'chosen-line' });

    /* the enlarged south, under the coast */
    var clip = draw(draw(svg, 'defs', {}), 'clipPath', { id: 'inset-clip' });
    var shape = { x: frame[0], y: frame[1], width: frame[2], height: frame[3], rx: 36 };
    draw(clip, 'rect', shape);
    var inset = draw(svg, 'g', { 'clip-path': 'url(#inset-clip)' });
    draw(inset, 'rect', shape).setAttribute('class', 'inset-sea');
    draw(inset, 'path', { d: map.inset.around, 'class': 'inset-around' });
    var near = draw(inset, 'g', { 'class': 'land' });
    map.inset.areas.forEach(function (area) { draw(near, 'path', { d: area.d, 'data-place': area.id }); });
    draw(near, 'path', { d: '', 'class': 'chosen-line' });
    draw(svg, 'rect', shape).setAttribute('class', 'inset-frame');
    /* the frame round the same piece of the map, and a line from each of its lower corners to the box */
    draw(svg, 'rect', { x: region[0], y: region[1], width: region[2], height: region[3], rx: 8, 'class': 'region' });
    [[region[0], frame[0] + 24], [region[0] + region[2], frame[0] + frame[2] - 24]].forEach(function (side) {
      draw(svg, 'path', { d: 'M' + side[0] + ' ' + (region[1] + region[3]) + 'L' + side[1] + ' ' + (frame[1] + 2), 'class': 'region-line' });
    });

    function put(element, x, y) {
      element.style.left = x / map.size[0] * 100 + '%';
      element.style.top = y / map.size[1] * 100 + '%';
      return box.appendChild(element);
    }
    box.appendChild(make('p', 'hint'));
    box.appendChild(make('div', 'map-key')).setAttribute('aria-hidden', 'true');
    /* from north to south, so that the reading order makes sense */
    spots().sort(function (a, b) { return a.y - b.y; }).forEach(function (area) {
      var pin = put(make('button', 'pin'), area.x, area.y);
      pin.type = 'button';
      pin.dataset.place = area.id;
    });
    put(make('p', 'south-title'), frame[0], frame[1]);
    map.inset.areas.forEach(function (area) {
      var name = put(make('span', 'area-name'), area.x, area.y);
      name.dataset.place = area.id;
      name.setAttribute('aria-hidden', 'true');              /* the icon tells it to a screen reader */
    });
    var bubble = box.appendChild(make('div', 'bubble'));
    bubble.setAttribute('aria-hidden', 'true');
    if (window.ResizeObserver) {
      var sizes = new ResizeObserver(placeBubble);
      sizes.observe(box);
      sizes.observe(bubble);                                  /* its text widens when the font arrives */
    }
    paintMap();
  }

  /* Every area with the place of its icon; those of Uusimaa stand in the enlarged south. */
  function spots() { return map.areas.concat(map.inset.areas).filter(function (area) { return area.x !== undefined; }); }

  function paintMap() {
    var box = $('map'), w = words();
    $('map-title').textContent = w.byArea(w[state.layer]);
    box.querySelector('.hint').textContent = w.tap;
    box.querySelector('.south-title').textContent = w.south;
    box.querySelector('.south-title').classList.remove('under');
    box.querySelectorAll('.pin').forEach(function (pin) {
      var id = pin.dataset.place, now = data.now[id];
      pin.hidden = !now || isBorrowed(id, state.layer);        /* without a figure of its own the area is only faint */
      if (pin.hidden) { return; }
      var t = now[state.layer], chosen = id === state.place;
      pin.className = 'pin ' + sky(t.level);
      pin.setAttribute('aria-label', describe(placeName(id), t.level, t.dir));
      pin.setAttribute('aria-pressed', String(chosen));
      pin.tabIndex = chosen ? 0 : -1;
      pin.textContent = '';
      pin.appendChild(symbol(t.level));
    });
    box.querySelectorAll('.area-name').forEach(function (name) {
      var town = T.towns(name.dataset.place, state.lang)[0];
      name.classList.toggle('alone', box.querySelector('.pin[data-place="' + name.dataset.place + '"]').hidden);
      name.textContent = placeName(name.dataset.place);
      if (town) { name.appendChild(make('small', null, town)); }
    });
    var seen = box.querySelectorAll('.pin:not([hidden])');
    if (!box.querySelector('.pin[tabindex="0"]:not([hidden])') && seen.length) { seen[0].tabIndex = 0; }
    box.querySelectorAll('path[data-place]').forEach(function (path) {
      var id = path.dataset.place;
      path.setAttribute('class', (id === state.place ? 'on ' : '') + (has(data.now, id) && isBorrowed(id, state.layer) ? 'faint' : ''));
    });
    box.querySelectorAll('.chosen-line').forEach(function (line) {
      var path = line.parentNode.querySelector('path.on');
      line.setAttribute('d', path ? path.getAttribute('d') : '');
    });
    paintLayers();
    paintKey();
    paintBubble();
  }

  /* The answer to a tap, in a bubble beside the tapped icon: the area, the disease with its level, and the arrow with
     its words. The disease is named here, because the title of the map has scrolled away by then. */
  function paintBubble() {
    var bubble = $('map').querySelector('.bubble'), w = words(), name = w[state.layer], t = data.now[state.place][state.layer];
    bubble.hidden = state.place === 'fi';
    $('map').querySelector('.hint').hidden = !bubble.hidden;
    if (bubble.hidden) { return; }
    var borrowed = isBorrowed(state.place, state.layer);
    bubble.classList.toggle('borrowed', borrowed);
    bubble.textContent = '';
    bubble.appendChild(make('b', null, placeName(state.place)));
    if (borrowed) { bubble.appendChild(make('span', null, w.notOwn)); }
    bubble.appendChild(make('span', 'level', (borrowed ? w.across(name) : name) + ': ' + lower(levelWord(t.level))));
    if (known(t.dir)) {
      var change = bubble.appendChild(make('span'));
      if (t.dir) { change.appendChild(T.icon('dir' + t.dir)); }
      change.appendChild(document.createTextNode(w.dirs[t.dir]));
    }
    bubble.appendChild(make('i', 'tail'));
    placeBubble();
  }

  /* Above, below or beside the icon: where it hides the least of the other icons and of the names. It never
     covers its own icon and never leaves the card. The name under its own icon weighs more than all the rest. */
  function placeBubble() {
    var box = $('map'), bubble = box.querySelector('.bubble');
    var spot = spots().filter(function (area) { return area.id === state.place; })[0];
    if (bubble.hidden || !spot) { return; }
    var base = box.getBoundingClientRect(), card = $('map-card').getBoundingClientRect(), edge = 6;
    var wide = bubble.offsetWidth, high = bubble.offsetHeight;
    var room = { left: card.left - base.left + edge, right: card.right - base.left - edge - wide, top: card.top - base.top + edge, bottom: card.bottom - base.top - edge - high };
    var x = base.width * spot.x / map.size[0], y = base.height * spot.y / map.size[1];
    var inTheWay = [], half = 0;
    box.querySelectorAll('.pin:not([hidden]), .area-name, .south-title, .map-key > :not([hidden]), .region').forEach(function (one) {
      var r = one.getBoundingClientRect(), pin = one.classList.contains('pin'), own = one.dataset.place === state.place;
      if (pin) { half = Math.max(half, r.width / 2); }
      if (!pin || !own) {
        /* the title of the enlarged south goes as a whole when a part of it would be covered */
        inTheWay.push({ left: r.left - base.left, right: r.right - base.left, top: r.top - base.top, bottom: r.bottom - base.top, weight: own ? 1000 : pin ? 3 : 1, whole: one.classList.contains('south-title') });
      }
    });
    var gap = (half || 20) + 11, best = null;
    function consider(left, top, cost) {
      if (left < room.left - 0.5 || left > room.right + 0.5 || top < room.top || top > room.bottom) { return; }
      inTheWay.forEach(function (r) {
        var over = Math.max(0, Math.min(r.right, left + wide) - Math.max(r.left, left)) * Math.max(0, Math.min(r.bottom, top + high) - Math.max(r.top, top));
        cost += r.weight * (r.whole ? +(over > 0) : over / ((r.right - r.left) * (r.bottom - r.top) || 1));
      });
      if (!best || cost < best.cost) { best = { left: left, top: top, cost: cost }; }
    }
    [0.5, 0.2, 0.8].forEach(function (share, i) {
      var left = Math.max(room.left, Math.min(room.right, x - wide * share));
      consider(left, y - gap - high, 0.1 * i);
      consider(left, y + gap, 0.1 * i + 0.2);                 /* a finger hides what stands below it */
      consider(x + gap, y - high * share, 0.1 * i + 0.1);
      consider(x - gap - wide, y - high * share, 0.1 * i + 0.1);
    });
    if (!best) { return; }
    bubble.style.left = best.left + 'px';
    bubble.style.top = best.top + 'px';
    var tail = bubble.querySelector('.tail');
    tail.style.left = Math.max(0, Math.min(wide, x - best.left)) + 'px';
    tail.style.top = Math.max(0, Math.min(high, y - best.top)) + 'px';
    /* the title of the enlarged south goes where the bubble would cut through its letters: its box has 3 empty pixels above them and 2 below */
    var title = box.querySelector('.south-title'), t = title.getBoundingClientRect(), b = bubble.getBoundingClientRect();
    title.classList.toggle('under', t.left < b.right && b.left < t.right && t.top + 3 < b.bottom && b.top < t.bottom - 2);
  }

  function paintLayers() {
    var box = $('layers');
    if (box.dataset.lang === state.lang) { return; }
    box.dataset.lang = state.lang;
    box.querySelectorAll('label').forEach(function (label) { label.remove(); });
    TILES.forEach(function (name) {
      var label = make('label');
      var input = make('input');
      input.type = 'radio';
      input.name = 'layer';
      input.value = name;
      input.checked = state.layer === name;
      input.addEventListener('change', function () {
        var w = words(), t = data.now[state.place][name], borrowed = isBorrowed(state.place, name);
        state.layer = name;
        paintMap();
        $('say').textContent = w.byArea(w[name]) + '. ' + (borrowed ? placeName(state.place) + ': ' + lower(w.notOwn) + '. ' : '') +
          describe(borrowed ? upper(w.whole) : placeName(state.place), t.level, t.dir);
      });
      label.appendChild(input);
      label.appendChild(make('span', null, words()[name]));
      box.appendChild(label);
    });
  }

  /* Beside Lapland, where there is no land: the five steps with their words, and what a faint area means. */
  function paintKey() {
    var box = $('map').querySelector('.map-key'), w = words();
    box.textContent = '';
    function row(sign, text) {
      var line = box.appendChild(make('span'));
      line.appendChild(sign);
      line.appendChild(make('span', null, text));
      return line;
    }
    for (var i = 0; i < 5; i++) {
      var disc = make('span', 'disc s' + i);
      disc.appendChild(symbol(i));
      row(disc, w.levels[i]);
    }
    var note = row(make('i', 'swatch'), w.notOwn);
    note.className = 'not-own';
    note.hidden = !$('map').querySelector('.land .faint');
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
    if (event.target.closest('.bubble')) { return; }
    var pin = event.target.closest('.pin'), name = event.target.closest('.area-name');
    var id = name ? name.dataset.place : event.detail === 0 && pin ? pin.dataset.place : placeUnder(event);
    if (!id) { return; }
    choosePlace(id === state.place ? 'fi' : id);
    var chosen = $('map').querySelector('.pin[data-place="' + id + '"]');
    if (pin && chosen) { chosen.focus({ preventScroll: true }); }
  }

  /* On the map and on the strip the arrow keys move to the next icon in that direction; Enter chooses it. */
  function moveFocus(event) {
    var to = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[event.key];
    var from = event.target.closest('button');
    if (!to || !from) { return; }
    var here = from.getBoundingClientRect(), best = null, least = Infinity;
    event.currentTarget.querySelectorAll('button:not([hidden])').forEach(function (button) {
      if (button === from) { return; }
      var there = button.getBoundingClientRect();
      var dx = there.left - here.left, dy = there.top - here.top;
      var along = dx * to[0] + dy * to[1], aside = Math.abs(dx * to[1]) + Math.abs(dy * to[0]);
      if (along <= 4) { return; }
      var cost = along + 2.2 * aside;
      if (cost < least) { least = cost; best = button; }
    });
    if (best) {
      event.preventDefault();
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

  /* The whole country decides what is in season. An area leaves out what is calm there, or the card would say that it is
     around. In fog nobody knows, so the row stays. */
  function around(name) {
    var found = seasonTile(state.place, name);
    return !!found && !!words()[name] && (state.place === 'fi' || found.borrowed || found.t.level !== 0);
  }

  function paintSeason() {
    var list = $('season-list');
    list.textContent = '';
    var shown = ((data.season && data.season.show) || []).filter(around);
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
      var text = make('span', 'season-text');
      text.appendChild(make('span', 'season-name', words()[name]));
      if (found.borrowed) { text.appendChild(make('span', 'whole', words().whole)); }
      if (known(t.level)) {
        var level = make('span', 'season-level');
        level.appendChild(make('span', null, levelWord(t.level) + (t.dir === 0 ? ',' : '')));
        level.appendChild(way(t.dir));
        text.appendChild(level);
      } else {
        text.appendChild(make('span', 'no-data', words().noData));
      }
      item.appendChild(text);
      item.appendChild(opensSign());
      opens(item, name);
      list.appendChild(item);
    });
  }

  /* Shares as whole percentages that add up to 100: what the rounding down leaves over goes to the largest remainders. */
  function percentages(shares) {
    var total = shares.reduce(function (sum, one) { return sum + one; }, 0) || 1;
    var exact = shares.map(function (one) { return +(100 * one / total).toFixed(6); });
    var whole = exact.map(Math.floor);
    var left = 100 - whole.reduce(function (sum, one) { return sum + one; }, 0);
    exact.map(function (one, i) { return i; }).sort(function (a, b) {
      return +(exact[b] - whole[b]).toFixed(6) - +(exact[a] - whole[a]).toFixed(6) || exact[b] - exact[a];
    }).slice(0, left).forEach(function (i) { whole[i]++; });
    return whole;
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
    var bar = make('div', 'parts'), shown = percentages(parts.map(function (part) { return part[1]; }));
    bar.setAttribute('aria-hidden', 'true');
    var key = make('ul', 'parts-key');
    parts.forEach(function (part, i) {
      if (!part[1]) { return; }
      var piece = make('span', 'part v-' + part[0]);
      piece.style.flex = part[1] + ' 1 0';
      bar.appendChild(piece);
      var item = make('li');
      item.appendChild(make('i', 'v-' + part[0]));
      item.appendChild(make('span', null, words()[part[0]]));
      item.appendChild(make('b', null, shown[i] + (state.lang === 'fi' ? '\u00a0%' : '%')));
      key.appendChild(item);
    });
    box.appendChild(bar);
    box.appendChild(key);
    var ill = data.now[state.place].ill20;
    $('quick-note').textContent = words().quickNote(!!ill && ofAll(ill));       /* the line of the people has told the place */
  }

  function paintFoot() {
    var foot = $('foot'), w = words();
    foot.textContent = '';
    foot.hidden = false;
    var list = make('ul');
    /* only who they are: each sheet names its own source in full, with a link */
    var who = ['lab', 'visits', 'wastewater', 'maripoc'].filter(function (key) { return data.updated && data.updated[T.sources[key].updated]; })
      .map(function (key) { return w[T.sources[key].name].split(',')[0]; });
    var from = list.appendChild(make('li'));
    from.appendChild(make('b', null, w.sources + ':'));                                /* or THL is taken for the maker of the page */
    from.appendChild(document.createTextNode(' ' + who.filter(function (name, i) { return who.indexOf(name) === i; }).join(', ')));
    list.appendChild(make('li', null, w.symbols));
    list.appendChild(make('li', null, w.updated(T.date(T.day(data.generated), state.lang))));
    foot.appendChild(list);
  }

  /* ---------- The sheet ---------- */

  /* What the level rests on, and in a second line which weeks it is compared with. */
  function sentence(name, t, national) {
    var w = words(), year = T.since[name] || T.sinceDefault;
    if (!known(t.level)) { return [w.unknown]; }
    /* with a handful of cases the level is held down, and a share of weeks would say more than the data do */
    var counted = name !== 'covid' && name !== 'colds';
    var held = (OWN_EDGES[name] || EDGES).filter(function (edge) { return t.pct >= edge; }).length > t.level && !(t.cases >= 10);
    if (counted && t.cases === 0 && t.pct === 0) { return [w.none]; }
    if (counted && (held || (known(t.cases) && t.cases < 3))) { return [w.few]; }
    /* An area is compared with the weeks of the whole country, so a record there need not be the highest in its own chart.
       A record counts the weeks of the pandemic too. */
    if (t.record && national) { return [w.record(year), name === 'covid' ? w.covidYears : '']; }
    var weeks = Math.min(99, Math.floor(t.pct));
    return [weeks > 0 ? w.calmer(weeks) : w.least, w.compared(year, !national, !T.notFromJanuary[name]) + ' ' + w.among[T.leftOut[name] || 'nothing']];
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
    var national = found.borrowed || state.place === 'fi';
    names.appendChild(make('p', 'sheet-place', national ? w.whole : placeName(state.place))).id = 'sheet-place';
    names.appendChild(levelLine('p', 'sheet-level', levelWord(t.level), t.dir));
    if (known(t.dir)) { names.appendChild(make('p', 'sheet-change', w.changes[t.dir])); }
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
    if (found.borrowed) { body.appendChild(make('p', 'small not-own', placeName(state.place) + ': ' + lower(w.notOwn))); }
    var said = sentence(name, t, national), basis = tile ? t.basis : 'lab';
    var first = body.appendChild(make('p', 'sentence', said[0]));
    if (said[1]) { body.appendChild(make('p', 'small compared', said[1])); }
    var chart = body.appendChild(make('div', 'chart-place'));
    var count = countLine(t, basis);
    if (count) { body.appendChild(count); }
    var sources = sourceLine(basis);
    body.appendChild(sources);

    sheet.showModal();
    document.documentElement.classList.add('locked');
    window.history.pushState({ sheet: name }, '');
    sheet.scrollTop = 0;

    /* the sheet opens at once; what the disease is and what helps join it as soon as their file is here */
    once('helps.json').then(function (all) {
      var help = all && all[name];
      if (!help) { return; }
      if (help.what && help.what[state.lang]) { first.before(make('p', 'small what', help.what[state.lang])); }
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
      /* what makes a small area comparable with the whole country; not where the chart of the country stands in for its own */
      if (own && !national && said[1]) { chart.before(make('p', 'small compared', w.areaSize)); }
      /* a chart of the country in the sheet of an area has its own heading; otherwise the title begins with the place */
      var headed = !own && !national, named = { lab: w.chartCases, visits: w.chartVisits, wastewater: w.chartRna }[basis];
      if (headed) { chart.appendChild(make('p', 'chart-whole', upper(w.whole))); }
      var drawn = own ? t : tile ? data.now.fi[name] : data.season.fi[name];         /* whose line it is, and so whose steps */
      T.chart(chart, seasons, {
        lang: state.lang, title: headed ? upper(named.title) : (national ? upper(w.whole) : placeName(state.place)) + ': ' + named.title,
        unit: named.unit, edges: drawn.edges, level: drawn.level, now: symbolFile(drawn.level),
        symbols: SYMBOLS.map(function (one, level) { return symbolFile(level, true); })
      });
    }).catch(function () {
      if (chart.isConnected) { chart.appendChild(make('p', 'chart-title', w.chartFailed)); }
    });
  }

  /* "44 todettua tapausta viikolla 51 (14.\u201320.12.)": the one figure beside the chart. A second one, per 100 000 or of
     the virus in wastewater, was compared with the last point of the chart. The seasonal diseases come without a count. */
  function countLine(t, basis) {
    if (basis === 'wastewater' || !known(t.cases) || !t.week) { return null; }
    var w = words(), week = T.weekOf(t.week), line = make('p', 'count');
    line.appendChild(make('b', null, T.number(t.cases, state.lang, 0)));
    line.appendChild(document.createTextNode(' ' + (basis === 'visits' ? w.visits : w.cases)(t.cases) + ' ' + w.inWeek(week.week) +
      ' (' + T.dates(week.from, week.to, state.lang) + ')'));
    return line;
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

  function helpPart(help) {
    var part = make('section');
    part.appendChild(make('h3', null, words().helps));
    var list = make('ul', 'help-list');
    help.items.forEach(function (entry) {
      var item = make('li');
      if (T.hasIcon(entry.icon)) { item.appendChild(T.icon(entry.icon)); }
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

  /* Its date is the day on which THL last updated its figures, but for wastewater that of the newest sample. */
  function sourceLine(basis) {
    var line = make('p', 'source');
    var source = T.sources[basis];
    var updated = data.updated && data.updated[source.updated], dated = basis === 'wastewater' ? 'newestSample' : 'sourceUpdated';
    line.appendChild(outside(source[state.lang], words()[source.name] + (updated ? words()[dated](T.date(T.day(updated), state.lang)) : '')));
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
  $('strip').addEventListener('click', onStripClick);
  $('strip').addEventListener('keydown', moveFocus);
  $('map').addEventListener('click', onMapClick);
  $('map').addEventListener('keydown', moveFocus);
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
  }

  start();
}());
