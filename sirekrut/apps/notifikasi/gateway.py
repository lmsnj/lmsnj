"""
Pengirim pesan lewat API gateway WhatsApp. Hanya memakai pustaka standar (urllib)
agar mudah dipasang di cPanel. `kirim_http` sengaja dipisah supaya bisa diganti di test.
"""
import json
import urllib.error
import urllib.parse
import urllib.request

TIMEOUT_DETIK = 20


class GalatGateway(Exception):
    pass


def kirim_http(url, data, headers):
    body = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(url, data=body, headers={"User-Agent": "SIREKRUT", **headers}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_DETIK) as resp:
            teks = resp.read().decode("utf-8", "replace")
            return resp.status, teks
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise GalatGateway(f"Koneksi ke gateway gagal: {e}") from e


def _json(teks):
    try:
        return json.loads(teks)
    except ValueError:
        return {}


def kirim_fonnte(sekolah, nomor, pesan):
    status, teks = kirim_http("https://api.fonnte.com/send", {"target": nomor, "message": pesan},
                              {"Authorization": sekolah.wa_token})
    data = _json(teks)
    if status != 200 or data.get("status") is False:
        raise GalatGateway(f"Fonnte menolak ({status}): {data.get('reason') or teks[:150]}")


def kirim_wablas(sekolah, nomor, pesan):
    if not sekolah.wa_gateway_url:
        raise GalatGateway("URL server Wablas belum diisi di pengaturan WhatsApp.")
    url = sekolah.wa_gateway_url.rstrip("/") + "/api/send-message"
    status, teks = kirim_http(url, {"phone": nomor, "message": pesan}, {"Authorization": sekolah.wa_token})
    data = _json(teks)
    if status != 200 or data.get("status") is False:
        raise GalatGateway(f"Wablas menolak ({status}): {data.get('message') or teks[:150]}")


PENYEDIA = {"fonnte": kirim_fonnte, "wablas": kirim_wablas}


def kirim(sekolah, nomor, pesan):
    if not sekolah.wa_token:
        raise GalatGateway("Token gateway belum diisi.")
    fungsi = PENYEDIA.get(sekolah.wa_gateway)
    if fungsi is None:
        raise GalatGateway(f"Penyedia gateway tidak dikenal: {sekolah.wa_gateway}")
    fungsi(sekolah, nomor, pesan)
