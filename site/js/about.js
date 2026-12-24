/* The About page: language, the way back, the arrows. Without JavaScript both languages show. */
(function () {
  'use strict';
  var T = window.Tautisaa;
  var lang = T.language();

  function apply() {
    var words = T.words[lang];
    document.documentElement.lang = lang;
    document.documentElement.classList.add('js');
    document.title = words.about + ' \u2013 ' + words.title;
    document.querySelectorAll('[data-t]').forEach(function (element) { element.textContent = words[element.dataset.t]; });
    var button = document.getElementById('language');
    button.textContent = words.language;
    button.lang = lang === 'fi' ? 'en' : 'fi';
    button.setAttribute('aria-label', words.languageName);
    /* the area and the language came along in the address, and go back the same way */
    ['home', 'back'].forEach(function (id) { document.getElementById(id).href = 'index.html' + window.location.search; });
  }

  document.querySelectorAll('[data-arrows] [data-dir]').forEach(function (item) {
    var name = T.words[item.parentNode.dataset.arrows].dirs[item.dataset.dir];
    item.prepend(T.icon('dir' + item.dataset.dir, name));
  });

  document.getElementById('language').addEventListener('click', function () {
    lang = lang === 'fi' ? 'en' : 'fi';
    T.store('lang', lang);
    var asked = new URLSearchParams(window.location.search);
    if (lang === 'en') { asked.set('lang', 'en'); } else { asked.delete('lang'); }
    window.history.replaceState(null, '', window.location.pathname + (asked.toString() ? '?' + asked : ''));
    apply();
  });

  apply();
}());
