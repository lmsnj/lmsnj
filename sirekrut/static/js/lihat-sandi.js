/* Tambahkan tombol ikon mata (tampilkan/sembunyikan) ke setiap input kata sandi. */
(function () {
  var MATA = '<svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.8" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" d="M2.036 12.322a1.012 1.012 0 0 1 0-.639C3.423 7.51 7.36 4.5 12 4.5c4.638 0 8.573 3.007 9.963 7.178.07.207.07.431 0 .639C20.577 16.49 16.64 19.5 12 19.5c-4.638 0-8.573-3.007-9.963-7.178Z"/><path stroke-linecap="round" stroke-linejoin="round" d="M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z"/></svg>';
  var MATA_CORET = '<svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.8" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" d="M3.98 8.223A10.477 10.477 0 0 0 1.934 12C3.226 16.338 7.244 19.5 12 19.5c.993 0 1.953-.138 2.863-.395M6.228 6.228A10.45 10.45 0 0 1 12 4.5c4.756 0 8.773 3.162 10.065 7.498a10.523 10.523 0 0 1-4.293 5.774M6.228 6.228 3 3m3.228 3.228 3.65 3.65m7.894 7.894L21 21m-3.228-3.228-3.65-3.65m0 0a3 3 0 1 0-4.243-4.243m4.242 4.242L9.88 9.88"/></svg>';

  function pasang(input) {
    if (input.dataset.lihatSandi) return;
    input.dataset.lihatSandi = "1";

    var bungkus = document.createElement("span");
    bungkus.className = "lihat-sandi";
    input.parentNode.insertBefore(bungkus, input);
    bungkus.appendChild(input);

    var tombol = document.createElement("button");
    tombol.type = "button";
    tombol.className = "lihat-sandi__tombol";
    tombol.setAttribute("aria-label", "Tampilkan kata sandi");
    tombol.innerHTML = MATA;
    tombol.addEventListener("click", function () {
      var terlihat = input.type === "password";
      input.type = terlihat ? "text" : "password";
      tombol.innerHTML = terlihat ? MATA_CORET : MATA;
      tombol.setAttribute("aria-label", terlihat ? "Sembunyikan kata sandi" : "Tampilkan kata sandi");
    });
    bungkus.appendChild(tombol);
  }

  function pindai(akar) {
    (akar || document).querySelectorAll('input[type="password"]').forEach(pasang);
  }

  document.addEventListener("DOMContentLoaded", function () { pindai(); });
  // Konten yang dimuat lewat htmx (mis. form di modal)
  document.addEventListener("htmx:afterSwap", function (e) { pindai(e.target); });
})();
