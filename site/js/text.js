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

      weeks: 'Viime viikot, kaikki taudit', now: 'nyt',
      map: 'Kartta', all: 'Kaikki',
      season: 'Kauden taudit',
      quick: 'Positiiviset pikatestit nyt',
      helps: 'Mikä auttaa',
      diseases: 'Taudit nyt',

      levels: ['Rauhallista', 'Vähän', 'Kohtalaisesti', 'Paljon', 'Erittäin paljon'],
      fog: 'Ei mittaustietoa', noData: 'Ei tietoa',
      dirs: { '2': 'nousee nopeasti', '1': 'nousee', '0': 'ennallaan', '-1': 'laskee', '-2': 'laskee nopeasti' },
      national: 'Koko maan tieto',
      across: function (name) { return name + ' koko Suomessa'; },

      ill: function (range) { return range + ' / 20 sairaana nyt'; },
      illness: 'jokin hengitystieinfektio,', estimate: 'arvio', nationalEstimate: 'koko Suomen arvio',
      calmer: function (n, year, area) {
        return (area ? 'Koko maassa ' : '') + n + NB + (n === 1 ? 'viikko sadasta on ollut tätä rauhallisempi' : 'viikkoa sadasta on ollut tätä rauhallisempia') +
          ' (vuodesta' + NB + year + ')';
      },
      record: function (year) { return 'Kahden viikon keskiarvo on nyt korkeampi kuin kertaakaan aiemmin (vuodesta' + NB + year + ')'; },
      few: 'Vain muutamia tapauksia', none: 'Ei tapauksia kahteen viikkoon',
      unknown: 'Mittaukset eivät riitä tason arvioimiseen',
      least: function (year, area) { return 'Nyt yhtä vähän kuin ' + (area ? 'koko' + NB + 'maan ' : '') + 'hiljaisimpina viikkoina (vuodesta' + NB + year + ')'; },

      week: function (n) { return 'Viikko ' + n; },
      weekSpan: function (a, b) { return 'Viikot ' + a + '\u2013' + b; },
      weekShort: function (n) { return 'vk' + NB + n; },
      cases: function (n) { return n === 1 ? 'todettu tapaus viikossa' : 'todettua tapausta viikossa'; },
      visits: function (n) { return n === 1 ? 'käynti viikossa' : 'käyntiä viikossa'; },
      rna: 'RNA jätevedessä',
      per: '/' + NB + '100' + NB + '000 asukasta',

      chartCases: 'Tapauksia viikossa /' + NB + '100' + NB + '000 asukasta, 2' + NB + 'viikon' + NB + 'keskiarvo',
      chartVisits: 'Käyntejä viikossa /' + NB + '100' + NB + '000 asukasta, 2' + NB + 'viikon' + NB + 'keskiarvo',
      chartRna: 'RNA jätevedessä, 2' + NB + 'näytteen' + NB + 'keskiarvo',
      thisSeason: 'Tämä kausi', earlier: 'Aiemmat kaudet',
      table: 'Luvut taulukkona', weekHead: 'Viikko',
      chartFailed: 'Kaaviota ei saatu ladattua.',
      chartHelp: 'Nuolinäppäimet siirtävät viikkoa.',

      close: 'Sulje',
      source: 'Lähde', sources: 'Lähteet',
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
      puumala: 'Mole fever', pertussis: 'Whooping cough', other: 'Others',

      weeks: 'Past weeks, all diseases', now: 'now',
      map: 'Map', all: 'All',
      season: 'In season',
      quick: 'Positive quick tests now',
      helps: 'What helps',
      diseases: 'Diseases now',

      levels: ['Calm', 'Low', 'Moderate', 'High', 'Very high'],
      fog: 'Not measured', noData: 'No data',
      dirs: { '2': 'rising fast', '1': 'rising', '0': 'steady', '-1': 'falling', '-2': 'falling fast' },
      national: 'National figure',
      across: function (name) { return name + ' across Finland'; },

      ill: function (range) { return range + ' in 20 ill now'; },
      illness: 'any respiratory infection,', estimate: 'estimate', nationalEstimate: 'estimate for all of Finland',
      calmer: function (n, year, area) {
        return n + ' of 100' + NB + 'weeks ' + (area ? 'in the whole country ' : '') + (n === 1 ? 'has' : 'have') + ' been calmer than this' +
          ' (since' + NB + year + ')';
      },
      record: function (year) { return 'The two-week average is now the highest on record (since' + NB + year + ')'; },
      few: 'Only a few cases', none: 'No cases in two weeks',
      unknown: 'Not enough measurements to give a level',
      least: function (year, area) { return 'As little now as in the ' + (area ? 'whole country\'s ' : '') + 'quietest weeks (since' + NB + year + ')'; },

      week: function (n) { return 'Week ' + n; },
      weekSpan: function (a, b) { return 'Weeks ' + a + '\u2013' + b; },
      weekShort: function (n) { return 'week' + NB + n; },
      cases: function (n) { return n === 1 ? 'confirmed case a week' : 'confirmed cases a week'; },
      visits: function (n) { return n === 1 ? 'visit a week' : 'visits a week'; },
      rna: 'RNA in wastewater',
      per: 'per 100' + NB + '000 people',

      chartCases: 'Cases a week per 100' + NB + '000 people, two-week' + NB + 'average',
      chartVisits: 'Visits a week per 100' + NB + '000 people, two-week' + NB + 'average',
      chartRna: 'RNA in wastewater, average of' + NB + 'two' + NB + 'samples',
      thisSeason: 'This season', earlier: 'Earlier seasons',
      table: 'The numbers as a table', weekHead: 'Week',
      chartFailed: 'The chart could not be loaded.',
      chartHelp: 'The arrow keys move the week.',

      close: 'Close',
      source: 'Source', sources: 'Sources',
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
