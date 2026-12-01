/*
 * Pencarian langsung: setiap <input type="search" name="q"> di dalam <form method="get">
 * memperbarui hasil saat mengetik (tanpa Enter, tanpa reload halaman).
 * Isi <main> diganti dengan versi baru dari server; kursor tetap di kotak pencarian.
 * Tanpa JavaScript, form tetap bekerja seperti biasa (tekan Enter).
 */
(function () {
  var JEDA = 350;
  var timer = null;
  var nomor = 0;

  function kotakCari(el) {
    return el && el.matches && el.matches('form[method="get"] input[type="search"][name="q"]');
  }

  function urlDari(form) {
    var url = new URL(form.getAttribute("action") || window.location.pathname, window.location.href);
    var data = new FormData(form);
    var params = new URLSearchParams();
    data.forEach(function (nilai, kunci) {
      if (kunci === "page") return; // kembali ke halaman 1 saat kata kunci berubah
      if (nilai !== "") params.append(kunci, nilai);
    });
    url.search = params.toString();
    return url.toString();
  }

  function cari(input) {
    var form = input.form;
    var main = document.querySelector("main");
    if (!main || !main.contains(form)) { form.requestSubmit ? form.requestSubmit() : form.submit(); return; }
    var semuaKotak = Array.prototype.slice.call(main.querySelectorAll('input[type="search"][name="q"]'));
    var urutan = semuaKotak.indexOf(input);
    var url = urlDari(form);
    var ini = ++nomor;
    main.setAttribute("aria-busy", "true");

    fetch(url, { headers: { "X-Requested-With": "cari-langsung" }, credentials: "same-origin" })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.text(); })
      .then(function (html) {
        if (ini !== nomor) return; // sudah ada ketikan yang lebih baru
        var baru = new DOMParser().parseFromString(html, "text/html").querySelector("main");
        if (!baru) { window.location.href = url; return; }
        var nilaiSekarang = input.value;
        var posisi = input.selectionStart;
        main.innerHTML = baru.innerHTML;
        history.replaceState(null, "", url);
        if (window.htmx) window.htmx.process(main); // aktifkan ulang atribut hx-* di konten baru
        var kotakBaru = main.querySelectorAll('input[type="search"][name="q"]')[urutan];
        if (kotakBaru) {
          kotakBaru.value = nilaiSekarang;
          kotakBaru.focus();
          try { kotakBaru.setSelectionRange(posisi, posisi); } catch (e) { /* abaikan */ }
        }
        document.dispatchEvent(new CustomEvent("cari-langsung:selesai", { detail: { url: url } }));
      })
      .catch(function () { if (ini === nomor) window.location.href = url; })
      .finally(function () { if (ini === nomor) main.removeAttribute("aria-busy"); });
  }

  document.addEventListener("input", function (e) {
    if (!kotakCari(e.target)) return;
    clearTimeout(timer);
    var input = e.target;
    timer = setTimeout(function () { cari(input); }, JEDA);
  });

  // Enter tetap langsung mencari (tanpa menunggu jeda), juga tanpa reload
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Enter" || !kotakCari(e.target)) return;
    e.preventDefault();
    clearTimeout(timer);
    cari(e.target);
  });
})();
