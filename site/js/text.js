/* Every word on the site, in Finnish and English, and the way numbers and dates are written. */
(function () {
  'use strict';
  var T = window.Tautisaa = window.Tautisaa || {};
  var NB = '\u00a0';     /* a space that does not break the line */

  T.words = {
    fi: {
      title: 'Tautisää',
      draft: 'Luonnos',
      about: 'Tietoa',
      back: 'Takaisin',
      language: 'EN',
      languageName: 'In English',
      place: 'Alue',
      skip: 'Siirry sisältöön',

      flu: 'Influenssa', covid: 'Korona', rsv: 'RSV', colds: 'Flunssa',
      norovirus: 'Norovirus', lyme: 'Borre\u00adlioosi', tbe: 'Puutiais\u00adaivotulehdus',
      puumala: 'Myyrä\u00adkuume', pertussis: 'Hinku\u00adyskä', other: 'Muut',

      weeks: 'Kunkin viikon pahin tauti', now: 'nyt',
      map: 'Kartta', all: 'Kaikki',
      byArea: function (name) { return name + ' alueittain'; },
      tap: 'Napauta aluetta', south: 'Uusimaa suurennettuna',
      season: 'Myös liikkeellä',
      quick: 'Yleisimmät pikatesteissä', quickNote: 'Osuus positiivisista testeistä, koko Suomi',
      helps: 'Mikä auttaa',
      diseases: 'Taudit nyt',

      levels: ['Rauhallista', 'Vähän', 'Kohtalaisesti', 'Paljon', 'Harvinaisen paljon'],
      fog: 'Ei mittaustietoa', noData: 'Ei tietoa',
      dirs: { '2': 'nousee nopeasti', '1': 'nousee', '0': 'ennallaan', '-1': 'laskee', '-2': 'laskee nopeasti' },
      /* in the past tense, so that it is not read as a forecast */
      changes: {
        '2': 'vähintään kaksinkertaistunut kahdessa viikossa', '1': 'noussut kahdessa viikossa', '0': 'ei selvää muutosta kahdessa viikossa',
        '-1': 'laskenut kahdessa viikossa', '-2': 'vähintään puolittunut kahdessa viikossa'
      },
      whole: 'koko Suomi', notOwn: 'Ei omaa tuoretta mittausta',
      across: function (name) { return name + ' koko Suomessa'; },

      ill: function (range) { return [range + NB + '/' + NB + '20', 'ihmisellä on hengitystieinfektio']; },
      illness: function (whole) { return 'Influenssa, korona, flunssa tai muu. ' + (whole ? 'Arvio koko Suomesta.' : 'Arvio.'); },
      against: function (when) { return when + ' verrattuna kunkin taudin aiempiin viikkoihin'; },

      calmer: function (n) { return n + NB + (n === 1 ? 'viikko sadasta on ollut tätä rauhallisempi' : 'viikkoa sadasta on ollut tätä rauhallisempia'); },
      least: 'Nyt yhtä vähän kuin hiljaisimpina viikkoina',
      record: function (year) { return 'Enemmän kuin kertaakaan vuoden ' + year + ' alun jälkeen'; },
      compared: function (year, area) { return 'Vertailussa ' + (area ? 'koko maan ' : '') + 'viikot vuodesta ' + year; },
      covidYears: 'Aiemmat koronavuodet eivät ole mukana.',
      few: 'Vain muutamia tapauksia', none: 'Ei tapauksia kahteen viikkoon',
      unknown: 'Mittaukset eivät riitä tason arvioimiseen',

      week: function (n) { return 'Viikko ' + n; },
      weekSpan: function (a, b) { return 'Viikot ' + a + '\u2013' + b; },
      weekShort: function (n) { return 'vk' + NB + n; },
      cases: function (n) { return n === 1 ? 'todettu tapaus' : 'todettua tapausta'; },
      visits: function (n) { return (n === 1 ? 'flunssakäynti' : 'flunssakäyntiä') + ' terveysasemilla'; },
      inWeek: function (n) { return 'viikolla' + NB + n; },

      chartCases: 'Todettuja tapauksia viikossa /' + NB + '100' + NB + '000' + NB + 'asukasta, 2' + NB + 'viikon' + NB + 'keskiarvo',
      chartVisits: 'Flunssakäyntejä terveysasemilla viikossa /' + NB + '100' + NB + '000' + NB + 'asukasta, 2' + NB + 'viikon' + NB + 'keskiarvo',
      chartRna: 'Koronavirusta jätevedessä, 2' + NB + 'näytteen' + NB + 'keskiarvo',
      thisSeason: 'Tämä kausi', earlier: 'Aiemmat kaudet',
      table: 'Luvut taulukkona', weekHead: 'Viikko', mondayHead: 'Ma',
      chartFailed: 'Kaaviota ei saatu ladattua.',

      close: 'Sulje',
      sources: 'Lähteet', updated: function (date) { return 'Päivitetty' + NB + date; },
      lab: 'THL, tartuntatautirekisteri',
      visitsSource: 'THL, terveysasemakäynnit',
      wastewater: 'THL, jätevesiseuranta',
      maripoc: 'ArcDia, MariPOC-pikatestit',
      old: function (list) { return 'Yli 10 päivää vanhaa tietoa: ' + list; },
      oldNames: { register: 'tartuntatautirekisteri', visits: 'terveysasemakäynnit', wastewater: 'jätevesi', maripoc: 'pikatestit' },
      loading: 'Haetaan tietoja…',
      failed: 'Tietoja ei saatu ladattua.',
      failedMore: 'Tarkista verkkoyhteys ja yritä uudelleen.',
      tooOld: function (date) { return 'Tiedot on päivitetty viimeksi ' + date + '.'; },
      retry: 'Yritä uudelleen',
      symbols: 'Sääsymbolit: Yr/NRK',

      months: ['tammi', 'helmi', 'maalis', 'huhti', 'touko', 'kesä', 'heinä', 'elo', 'syys', 'loka', 'marras', 'joulu']
    },

    en: {
      title: 'Disease Weather',
      draft: 'Draft',
      about: 'About',
      back: 'Back',
      language: 'FI',
      languageName: 'Suomeksi',
      place: 'Area',
      skip: 'Skip to content',

      flu: 'Flu', covid: 'Covid', rsv: 'RSV', colds: 'Colds',
      norovirus: 'Norovirus', lyme: 'Lyme disease', tbe: 'Tick-borne encephalitis',
      puumala: 'Vole fever', pertussis: 'Whooping cough', other: 'Others',

      weeks: 'The worst disease of each week', now: 'now',
      map: 'Map', all: 'All',
      byArea: function (name) { return name + ' by area'; },
      tap: 'Tap an area', south: 'Uusimaa enlarged',
      season: 'Also around now',
      quick: 'Most common in quick tests', quickNote: 'Share of positive tests, all of Finland',
      helps: 'What helps',
      diseases: 'Diseases now',

      levels: ['Calm', 'Low', 'Moderate', 'High', 'Unusually high'],
      fog: 'Not measured', noData: 'No data',
      dirs: { '2': 'rising fast', '1': 'rising', '0': 'steady', '-1': 'falling', '-2': 'falling fast' },
      changes: {
        '2': 'at least doubled in two weeks', '1': 'up in two weeks', '0': 'no clear change in two weeks',
        '-1': 'down in two weeks', '-2': 'at least halved in two weeks'
      },
      whole: 'all Finland', notOwn: 'No recent measurement of its own',
      across: function (name) { return name + ' across Finland'; },

      ill: function (range) { return [range + NB + 'in' + NB + '20', 'people have a respiratory infection']; },
      illness: function (whole) { return 'Flu, covid, a cold or something else. ' + (whole ? 'An estimate for all of Finland.' : 'An estimate.'); },
      against: function (when) { return when + ' compared with each disease\'s own earlier weeks'; },

      calmer: function (n) { return n + ' of 100' + NB + 'weeks ' + (n === 1 ? 'has' : 'have') + ' been calmer than this'; },
      least: 'As little now as in the quietest weeks',
      record: function (year) { return 'More than at any time since the start of ' + year; },
      compared: function (year, area) { return 'Compared with the weeks ' + (area ? 'of all Finland ' : '') + 'since ' + year; },
      covidYears: 'The earlier covid years are not included.',
      few: 'Only a few cases', none: 'No cases in two weeks',
      unknown: 'Not enough measurements to give a level',

      week: function (n) { return 'Week ' + n; },
      weekSpan: function (a, b) { return 'Weeks ' + a + '\u2013' + b; },
      weekShort: function (n) { return 'week' + NB + n; },
      cases: function (n) { return n === 1 ? 'confirmed case' : 'confirmed cases'; },
      visits: function (n) { return n === 1 ? 'visit to a health centre for a cold' : 'visits to health centres for colds'; },
      inWeek: function (n) { return 'in week' + NB + n; },

      chartCases: 'Confirmed cases a week per' + NB + '100' + NB + '000' + NB + 'people, two-week' + NB + 'average',
      chartVisits: 'Visits to health centres for colds a week per' + NB + '100' + NB + '000' + NB + 'people, two-week' + NB + 'average',
      chartRna: 'Covid virus in wastewater, average of' + NB + 'two' + NB + 'samples',
      thisSeason: 'This season', earlier: 'Earlier seasons',
      table: 'The numbers as a table', weekHead: 'Week', mondayHead: 'Mon',
      chartFailed: 'The chart could not be loaded.',

      close: 'Close',
      sources: 'Sources', updated: function (date) { return 'Updated' + NB + date; },
      lab: 'THL, Infectious Diseases Register',
      visitsSource: 'THL, visits to health centres',
      wastewater: 'THL, wastewater surveillance',
      maripoc: 'ArcDia, MariPOC quick tests',
      old: function (list) { return 'More than 10 days old: ' + list; },
      oldNames: { register: 'Infectious Diseases Register', visits: 'visits to health centres', wastewater: 'wastewater', maripoc: 'quick tests' },
      loading: 'Loading…',
      failed: 'The data could not be loaded.',
      failedMore: 'Check your connection and try again.',
      tooOld: function (date) { return 'The data were last updated on ' + date + '.'; },
      retry: 'Try again',
      symbols: 'Weather symbols: Yr/NRK',

      months: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
    }
  };

  /* Where each kind of figure comes from. */
  T.sources = {
    lab: {
      name: 'lab', updated: 'register',
      fi: 'https://sampo.thl.fi/pivot/prod/fi/ttr/casesweek/fact_ttr_casesweek',
      en: 'https://sampo.thl.fi/pivot/prod/en/ttr/casesweek/fact_ttr_casesweek'
    },
    visits: {
      name: 'visitsSource', updated: 'visits',
      fi: 'https://sampo.thl.fi/pivot/prod/fi/avopika/pikarap04/fact_ahil_pikarap04',
      en: 'https://sampo.thl.fi/pivot/prod/fi/avopika/pikarap04/fact_ahil_pikarap04'   /* no English version */
    },
    wastewater: {
      name: 'wastewater', updated: 'wastewater',
      fi: 'https://www.thl.fi/episeuranta/jatevesi/jatevesiseuranta_viikkoraportti.html',
      en: 'https://www.thl.fi/episeuranta/jatevesi/wastewater_weekly_report.html'
    },
    maripoc: {
      name: 'maripoc', updated: 'maripoc',
      fi: 'https://www.arcdia.com/maricloud',
      en: 'https://www.arcdia.com/maricloud'
    }
  };

  /* The main towns of an area, for the list of places and the enlarged south: not everybody knows
     which wellbeing services county they live in. */
  var TOWNS = {
    varsinaissuomi: ['Turku', 'Salo'], satakunta: ['Pori', 'Rauma'], kantahame: ['Hämeenlinna', 'Riihimäki'], pirkanmaa: ['Tampere'],
    paijathame: ['Lahti'], kymenlaakso: ['Kouvola', 'Kotka'], etelakarjala: ['Lappeenranta', 'Imatra'], etelasavo: ['Mikkeli', 'Savonlinna'],
    pohjoissavo: ['Kuopio', 'Iisalmi'], pohjoiskarjala: ['Joensuu'], keskisuomi: ['Jyväskylä'], etelapohjanmaa: ['Seinäjoki'],
    pohjanmaa: ['Vaasa'], keskipohjanmaa: ['Kokkola'], pohjoispohjanmaa: ['Oulu'], kainuu: ['Kajaani'], lappi: ['Rovaniemi'],
    lansiuusimaa: ['Espoo', 'Lohja'], keskiuusimaa: ['Hyvinkää', 'Järvenpää'], itauusimaa: ['Porvoo'], ahvenanmaa: ['Maarianhamina']
  };
  T.towns = function (id, lang) { return id === 'ahvenanmaa' && lang === 'en' ? ['Mariehamn'] : TOWNS[id] || []; };

  /* The first year of the weeks that the level is compared with (DESIGN.md, "The reference"). */
  T.since = { covid: 2025, colds: 2023 };
  T.sinceDefault = 2018;

  /* Numbers: Finnish 1 411 and 25,0 - English 1 411 and 25.0. */
  T.number = function (value, lang, decimals) {
    if (value === null || value === undefined || isNaN(value)) { return ''; }
    if (value === 0) { return '0'; }
    if (decimals === undefined) { decimals = Math.abs(value) >= 100 ? 0 : Math.abs(value) >= 10 ? 1 : 2; }
    var parts = Math.abs(value).toFixed(decimals).split('.');
    var whole = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, NB);
    return (value < 0 ? '\u2212' : '') + whole + (parts[1] ? (lang === 'fi' ? ',' : '.') + parts[1] : '');
  };

  /* Dates are kept in UTC, so that the reader's time zone cannot move a day. */
  T.day = function (iso) { return new Date(iso.slice(0, 10) + 'T00:00:00Z'); };

  T.monday = function (year, week) {
    var fourth = new Date(Date.UTC(year, 0, 4));
    var weekday = (fourth.getUTCDay() + 6) % 7;
    return new Date(fourth.getTime() + ((week - 1) * 7 - weekday) * 864e5);
  };

  T.weekOf = function (id) {
    var parts = id.split('-W');
    var monday = T.monday(+parts[0], +parts[1]);
    return { year: +parts[0], week: +parts[1], from: monday, to: new Date(monday.getTime() + 6 * 864e5) };
  };

  T.date = function (date, lang) {
    return lang === 'fi' ? date.getUTCDate() + '.' + (date.getUTCMonth() + 1) + '.'
      : date.getUTCDate() + NB + T.words.en.months[date.getUTCMonth()];
  };

  /* 24.12.2026 or 24 December 2026 */
  T.fullDate = function (date, lang) {
    return date.toLocaleDateString(lang === 'fi' ? 'fi-FI' : 'en-GB',
      { day: 'numeric', month: lang === 'fi' ? 'numeric' : 'long', year: 'numeric', timeZone: 'UTC' }).replace(/ /g, NB);
  };

  T.dates = function (from, to, lang) {
    if (from.getUTCMonth() === to.getUTCMonth()) {
      return from.getUTCDate() + (lang === 'fi' ? '.' : '') + '\u2013' + T.date(to, lang);
    }
    return T.date(from, lang) + (lang === 'fi' ? '\u2013' : NB + '\u2013' + NB) + T.date(to, lang);
  };

  /* Small helpers that several files use. */
  T.make = function (tag, className, text) {
    var element = document.createElement(tag);
    if (className) { element.className = className; }
    if (text !== undefined && text !== null) { element.textContent = text; }
    return element;
  };

  T.store = function (key, value) {
    try {
      if (value === undefined) { return window.localStorage.getItem('tautisaa.' + key); }
      window.localStorage.setItem('tautisaa.' + key, value);
    } catch (error) { /* a private window: nothing is kept */ }
    return null;
  };

  T.language = function () {
    var asked = new URLSearchParams(window.location.search).get('lang');
    if (asked === 'fi' || asked === 'en') { return asked; }
    var kept = T.store('lang');
    return kept === 'en' ? 'en' : 'fi';
  };
}());
