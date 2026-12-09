"""Qué distro es esta compu, para dar el comando de instalación correcto (pacman, apt, dnf o zypper).
Lo mismo que lib/paquetes.sh del instalador, en Python y solo de lectura: Lexa nunca corre sudo."""
import shutil

# nombre de Arch -> (apt, dnf, zypper)
_NOMBRES = {
    "ydotool": ("ydotool", "ydotool", "ydotool"),
    "python-cairo": ("python3-gi-cairo", "python3-cairo", "python3-gobject-cairo"),
    "pipewire": ("pipewire-bin", "pipewire-utils", "pipewire-tools"),
}
_INSTALAR = {"pacman": "sudo pacman -S {p}", "apt": "sudo apt install {p}", "dnf": "sudo dnf install {p}",
             "zypper": "sudo zypper install {p}"}


def gestor(which_fn=None):
    """'pacman' | 'apt' | 'dnf' | 'zypper' | ''."""
    w = which_fn or shutil.which
    for g, nombre in (("pacman", "pacman"), ("apt-get", "apt"), ("dnf", "dnf"), ("zypper", "zypper")):
        try:
            if w(g):
                return nombre
        except Exception:
            pass
    return ""


def comando_instalar(paquete, which_fn=None):
    """'sudo apt install ydotool' (con el nombre de esa distro); el de Arch si no se reconoce el gestor."""
    g = gestor(which_fn) or "pacman"
    if g != "pacman" and paquete in _NOMBRES:
        paquete = _NOMBRES[paquete][("apt", "dnf", "zypper").index(g)]
    return _INSTALAR[g].format(p=paquete)


def comando_hyprwhspr(which_fn=None):
    """hyprwhspr: AUR en Arch; en Debian/Ubuntu/Fedora/openSUSE, su instalador oficial."""
    w = which_fn or shutil.which
    if gestor(which_fn) == "pacman":
        for aur in ("paru", "yay"):
            try:
                if w(aur):
                    return f"{aur} -S hyprwhspr"
            except Exception:
                pass
        return "paru -S hyprwhspr"
    return "curl -fsSL https://hyprwhspr.com/install.sh | bash"
