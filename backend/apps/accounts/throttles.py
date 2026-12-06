"""Pembatas percobaan login.

Siswa satu sekolah biasanya memakai WiFi yang sama, sehingga di server mereka terlihat dari SATU
alamat IP. Kalau batas dihitung per IP saja, satu lab yang login bersamaan langsung tertolak.
Karena itu batas utama dihitung per AKUN (+ IP): menebak password satu akun tetap dibatasi ketat,
sedangkan batas per IP dibuat longgar, hanya untuk menahan serangan ke banyak akun sekaligus.
"""

from rest_framework.throttling import SimpleRateThrottle


class LoginAccountThrottle(SimpleRateThrottle):
    """Maks. `login` (mis. 10/menit) percobaan untuk satu username dari satu alamat."""

    scope = "login"

    def get_cache_key(self, request, view):
        username = str(request.data.get("username", "")).strip().lower()
        return self.cache_format % {"scope": self.scope, "ident": f"{self.get_ident(request)}:{username}"}


class LoginNetworkThrottle(SimpleRateThrottle):
    """Batas longgar per alamat IP (`login_network`), cukup untuk ratusan siswa satu sekolah."""

    scope = "login_network"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}
