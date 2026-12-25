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

      weeks: 'Kunkin viikon poikkeuksellisin tauti', tapWeek: 'Napauta viikkoa', now: 'nyt',
      map: 'Kartta', all: 'Kaikki',
      byArea: function (name) { return name + ' alueittain'; },
      tap: 'Napauta aluetta', south: 'Uusimaa suurennettuna',
      season: 'Myös liikkeellä',
      quick: 'Yleisimmät pikatesteissä', quickNote: function (told) { return 'Osuus positiivisista testeistä' + (told ? '' : ', arvio, koko Suomi'); },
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
      whole: 'koko Suomi', notOwn: 'Ei omaa mittausta',
      across: function (name) { return name + ' koko Suomessa'; },

      ill: function (range) { return [range + NB + '/' + NB + '20', 'ihmisellä on hengitystieinfektio']; },
      /* the usual number is that of rules.ill_of_20 with a season factor of 1 */
      illness: function (area) { return 'Influenssa, korona, flunssa tai muu. Tavallisesti 1\u20132. Arvio, ' + (area || 'koko Suomi') + '.'; },
      against: function (when) { return when + '. Kutakin tautia verrataan sen omiin aiempiin viikkoihin koko maassa.'; },

      calmer: function (n) { return n + NB + (n === 1 ? 'viikko sadasta on ollut tätä rauhallisempi' : 'viikkoa sadasta on ollut tätä rauhallisempia'); },
      least: 'Nyt yhtä vähän kuin hiljaisimpina viikkoina',
      record: function (year) { return 'Enemmän kuin kertaakaan vuoden ' + year + ' alun jälkeen'; },
      compared: function (year, area, january) { return 'Vertailussa ' + (area ? 'koko maan ' : '') + 'viikot ' + (january ? 'tammikuusta ' : 'vuodesta ') + year + '.'; },
      /* by what T.leftOut says of the disease */
      among: { nothing: 'Kesät ovat mukana.', pandemic: 'Kesät ovat mukana, korona-aika ei.', covidYears: 'Kesät ovat mukana, aiemmat koronavuodet eivät.' },
      areaSize: 'Alueen koko on otettu huomioon.',
      covidYears: 'Aiemmat koronavuodet eivät ole mukana.',
      few: 'Vain muutamia tapauksia', none: 'Ei tapauksia kahteen viikkoon',
      unknown: 'Mittaukset eivät riitä tason arvioimiseen',

      week: function (n) { return 'Viikko ' + n; },
      weekSpan: function (a, b) { return 'Viikot ' + a + '\u2013' + b; },
      weekShort: function (n) { return 'vk' + NB + n; },
      cases: function (n) { return n === 1 ? 'todettu tapaus' : 'todettua tapausta'; },
      visits: function (n) { return (n === 1 ? 'flunssakäynti' : 'flunssakäyntiä') + ' terveysasemilla'; },
      inWeek: function (n) { return 'viikolla' + NB + n; },

      /* the short title of the chart, after the name of the place, and the long one with the unit, where the figures are */
      chartCases: {
        title: 'todetut tapaukset, 2' + NB + 'viikon' + NB + 'keskiarvo',
        unit: 'Todettuja tapauksia viikossa /' + NB + '100' + NB + '000' + NB + 'asukasta, 2' + NB + 'viikon' + NB + 'keskiarvo'
      },
      chartVisits: {
        title: 'flunssakäynnit terveysasemilla, 2' + NB + 'viikon' + NB + 'keskiarvo',
        unit: 'Flunssakäyntejä terveysasemilla viikossa /' + NB + '100' + NB + '000' + NB + 'asukasta, 2' + NB + 'viikon' + NB + 'keskiarvo'
      },
      /* THL: "miljoonaa RNA-kopiota / 1000 henkilöä / vrk" */
      chartRna: {
        title: 'koronavirus jätevedessä, 2' + NB + 'näytteen' + NB + 'keskiarvo',
        unit: 'Koronavirusta jätevedessä, miljoonaa RNA-kopiota /' + NB + '1' + NB + '000' + NB + 'henkilöä /' + NB + 'vrk, 2' + NB + 'näytteen' + NB + 'keskiarvo'
      },
      thisSeason: 'Tämä kausi', earlier: 'Aiemmat kaudet', highest: 'korkein',
      table: 'Luvut taulukkona', weekHead: 'Viikko', mondayHead: 'Ma',
      chartFailed: 'Kaaviota ei saatu ladattua.',

      close: 'Sulje',
      sources: 'Lähteet', updated: function (date) { return 'Päivitetty' + NB + date; },
      lab: 'THL, tartuntatautirekisteri',
      visitsSource: 'THL, terveysasemakäynnit',
      wastewater: 'THL, jätevesiseuranta',
      maripoc: 'ArcDia, MariPOC-pikatestit',
      sourceUpdated: function (date) { return ', päivitetty' + NB + date; }, newestSample: function (date) { return ', uusin näyte' + NB + date; },
      old: function (list) { return 'Vanhaa tietoa: ' + list; },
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

      weeks: 'The most unusual disease of each week', tapWeek: 'Tap a week', now: 'now',
      map: 'Map', all: 'All',
      byArea: function (name) { return name + ' by area'; },
      tap: 'Tap an area', south: 'Uusimaa enlarged',
      season: 'Also around now',
      quick: 'Most common in quick tests', quickNote: function (told) { return 'Share of positive tests' + (told ? '' : ', an estimate, all of Finland'); },
      helps: 'What helps',
      diseases: 'Diseases now',

      levels: ['Calm', 'Low', 'Moderate', 'High', 'Unusually high'],
      fog: 'Not measured', noData: 'No data',
      dirs: { '2': 'rising fast', '1': 'rising', '0': 'steady', '-1': 'falling', '-2': 'falling fast' },
      changes: {
        '2': 'at least doubled in two weeks', '1': 'up in two weeks', '0': 'no clear change in two weeks',
        '-1': 'down in two weeks', '-2': 'at least halved in two weeks'
      },
      whole: 'all Finland', notOwn: 'No measurement of its own',
      across: function (name) { return name + ' across Finland'; },

      ill: function (range) { return [range + NB + 'in' + NB + '20', 'people have a respiratory infection']; },
      illness: function (area) { return 'Flu, covid, a cold or something else. Usually 1\u20132. An estimate for ' + (area || 'all of Finland') + '.'; },
      against: function (when) { return when + '. Each disease is compared with its own earlier weeks in all of Finland.'; },

      calmer: function (n) { return n + ' of 100' + NB + 'weeks ' + (n === 1 ? 'has' : 'have') + ' been calmer than this'; },
      least: 'As little now as in the quietest weeks',
      record: function (year) { return 'More than at any time since the start of ' + year; },
      compared: function (year, area, january) { return 'Compared with the weeks ' + (area ? 'of all Finland ' : '') + 'since ' + (january ? 'January ' : '') + year + '.'; },
      among: {
        nothing: 'Summers are included.', pandemic: 'Summers are included, the pandemic weeks are not.',
        covidYears: 'Summers are included, the earlier covid years are not.'
      },
      areaSize: 'The size of the area is taken into account.',
      covidYears: 'The earlier covid years are not included.',
      few: 'Only a few cases', none: 'No cases in two weeks',
      unknown: 'Not enough measurements to give a level',

      week: function (n) { return 'Week ' + n; },
      weekSpan: function (a, b) { return 'Weeks ' + a + '\u2013' + b; },
      weekShort: function (n) { return 'week' + NB + n; },
      cases: function (n) { return n === 1 ? 'confirmed case' : 'confirmed cases'; },
      visits: function (n) { return n === 1 ? 'visit to a health centre for a cold' : 'visits to health centres for colds'; },
      inWeek: function (n) { return 'in week' + NB + n; },

      chartCases: {
        title: 'confirmed cases, two-week' + NB + 'average',
        unit: 'Confirmed cases a week per' + NB + '100' + NB + '000' + NB + 'people, two-week' + NB + 'average'
      },
      chartVisits: {
        title: 'visits to health centres for colds, two-week' + NB + 'average',
        unit: 'Visits to health centres for colds a week per' + NB + '100' + NB + '000' + NB + 'people, two-week' + NB + 'average'
      },
      chartRna: {
        title: 'covid virus in wastewater, average of' + NB + 'two' + NB + 'samples',
        unit: 'Covid virus in wastewater, millions of RNA copies per' + NB + '1' + NB + '000' + NB + 'people a' + NB + 'day, average of' + NB + 'two' + NB + 'samples'
      },
      thisSeason: 'This season', earlier: 'Earlier seasons', highest: 'highest',
      table: 'The numbers as a table', weekHead: 'Week', mondayHead: 'Mon',
      chartFailed: 'The chart could not be loaded.',

      close: 'Close',
      sources: 'Sources', updated: function (date) { return 'Updated' + NB + date; },
      lab: 'THL, Infectious Diseases Register',
      visitsSource: 'THL, visits to health centres',
      wastewater: 'THL, wastewater surveillance',
      maripoc: 'ArcDia, MariPOC quick tests',
      sourceUpdated: function (date) { return ', updated' + NB + date; }, newestSample: function (date) { return ', latest sample' + NB + date; },
      old: function (list) { return 'Old data: ' + list; },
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
  /* They begin in January, but the first figure of tick-borne encephalitis is from May 2018. */
  T.notFromJanuary = { tbe: true };
  /* What is left out of them: the pandemic, for the diseases that its measures held down, or the earlier covid years. */
  T.leftOut = { flu: 'pandemic', rsv: 'pandemic', norovirus: 'pandemic', pertussis: 'pandemic', covid: 'covidYears' };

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
