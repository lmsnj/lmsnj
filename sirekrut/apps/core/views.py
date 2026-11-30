from django.shortcuts import redirect, render


def root(request):
    if request.user.is_authenticated:
        return redirect("core:beranda")
    return redirect("akun:masuk")


def csrf_gagal(request, reason=""):
    return render(request, "403_csrf.html", status=403)
