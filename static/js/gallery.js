/* Galeria zdjęć na karcie zwierzęcia: strzałki, miniatury, klawiatura i przesunięcie palcem.
   Bez JS strona działa jak wcześniej: pierwsze zdjęcie + miniatury jako zwykłe linki. */
(function () {
  'use strict';

  document.querySelectorAll('[data-gallery]').forEach(function (root) {
    var slides = [].slice.call(root.querySelectorAll('[data-slide]'));
    if (slides.length < 2) return;

    var thumbs = [].slice.call(root.querySelectorAll('[data-gallery-thumb]'));
    var counter = root.querySelector('[data-gallery-current]');
    var stage = root.querySelector('.main');
    var index = 0;

    function preload(i) {
      var img = slides[(i + slides.length) % slides.length].querySelector('img');
      if (img) { var warm = new Image(); warm.src = img.src; }
    }

    function show(i) {
      index = (i + slides.length) % slides.length;
      slides.forEach(function (slide, k) { slide.hidden = k !== index; });
      thumbs.forEach(function (thumb, k) {
        if (k === index) thumb.setAttribute('aria-current', 'true');
        else thumb.removeAttribute('aria-current');
      });
      if (counter) counter.textContent = String(index + 1);
      preload(index + 1);
      preload(index - 1);
    }

    root.querySelector('[data-gallery-prev]').addEventListener('click', function () { show(index - 1); });
    root.querySelector('[data-gallery-next]').addEventListener('click', function () { show(index + 1); });

    thumbs.forEach(function (thumb, k) {
      thumb.addEventListener('click', function (e) { e.preventDefault(); show(k); });
    });

    stage.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowLeft') { e.preventDefault(); show(index - 1); }
      else if (e.key === 'ArrowRight') { e.preventDefault(); show(index + 1); }
    });

    // Przesunięcie palcem: tylko ruch głównie poziomy, żeby nie blokować przewijania strony.
    var startX = null, startY = null;
    stage.addEventListener('pointerdown', function (e) {
      if (e.target.closest('button')) return;
      startX = e.clientX; startY = e.clientY;
    });
    stage.addEventListener('pointerup', function (e) {
      if (startX === null) return;
      var dx = e.clientX - startX, dy = e.clientY - startY;
      startX = startY = null;
      if (Math.abs(dx) > 40 && Math.abs(dx) > Math.abs(dy)) show(index + (dx < 0 ? 1 : -1));
    });
    stage.addEventListener('pointercancel', function () { startX = startY = null; });

    root.classList.add('is-ready');
    preload(1);
  });
})();