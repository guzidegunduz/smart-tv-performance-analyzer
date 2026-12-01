#!/usr/bin/env python3

import importlib.util
import os
import platform
import shutil
import sys

from pathlib import Path


def ok(text):
    print(f"[ OK ] {text}")


def warning(text):
    print(f"[UYARI] {text}")


def error(text):
    print(f"[HATA] {text}")


print()
print("=" * 60)
print("SMART TV PERFORMANCE ANALYZER - SİSTEM KONTROLÜ")
print("=" * 60)
print()

problems = 0

# ------------------------------------------------------------
# OPERATING SYSTEM
# ------------------------------------------------------------

system = platform.system()

if system == "Linux":
    ok(f"İşletim sistemi: {system}")
else:
    error(
        f"İşletim sistemi: {system}. "
        "TV test modülü şu anda Linux gerektiriyor."
    )
    problems += 1


# ------------------------------------------------------------
# PYTHON
# ------------------------------------------------------------

version = sys.version_info

if version >= (3, 10):
    ok(
        "Python: "
        f"{version.major}."
        f"{version.minor}."
        f"{version.micro}"
    )
else:
    error("Python 3.10 veya üzeri gerekli.")
    problems += 1

print(f"       Python yolu: {sys.executable}")


# ------------------------------------------------------------
# PYTHON PACKAGES
# ------------------------------------------------------------

modules = {
    "tkinter": "Tkinter",
    "PIL": "Pillow",
    "numpy": "NumPy",
    "pandas": "Pandas",
    "matplotlib": "Matplotlib",
}

print()
print("Python bağımlılıkları:")

for module, display_name in modules.items():

    if importlib.util.find_spec(module):
        ok(display_name)
    else:
        error(f"{display_name} bulunamadı.")
        problems += 1


# ------------------------------------------------------------
# SYSTEM COMMANDS
# ------------------------------------------------------------

print()
print("Sistem komutları:")

commands = {
    "script": "Terminal PTY kaydı",
    "xdg-open": "Dosya/rapor açma",
    "picocom": "TV seri terminal bağlantısı",
}

for command, description in commands.items():

    location = shutil.which(command)

    if location:
        ok(
            f"{description}: "
            f"{location}"
        )
    else:
        error(
            f"{description} için "
            f"'{command}' bulunamadı."
        )
        problems += 1


# ------------------------------------------------------------
# SERIAL PORTS
# ------------------------------------------------------------

print()
print("Seri portlar:")

ports = []

for pattern in (
    "ttyUSB*",
    "ttyACM*",
):

    ports.extend(
        sorted(
            Path("/dev").glob(pattern)
        )
    )

if not ports:

    warning(
        "USB seri port bulunamadı. "
        "TV bağlı değilse bu normaldir."
    )

else:

    for port in ports:

        readable = os.access(
            port,
            os.R_OK,
        )

        writable = os.access(
            port,
            os.W_OK,
        )

        if readable and writable:

            ok(
                f"{port} "
                "(okuma/yazma erişimi var)"
            )

        else:

            warning(
                f"{port} "
                "(erişim izni yetersiz olabilir)"
            )


# ------------------------------------------------------------
# STABLE SERIAL IDS
# ------------------------------------------------------------

by_id = Path(
    "/dev/serial/by-id"
)

if by_id.exists():

    print()
    print("Kalıcı cihaz yolları:")

    for item in sorted(
        by_id.iterdir()
    ):

        try:

            print(
                f"       {item} "
                f"-> {item.resolve()}"
            )

        except OSError:
            pass


# ------------------------------------------------------------
# RESULT
# ------------------------------------------------------------

print()
print("=" * 60)

if problems:

    print(
        f"Kontrol tamamlandı: "
        f"{problems} temel sorun bulundu."
    )

else:

    print(
        "Kontrol tamamlandı: "
        "temel çalışma ortamı hazır."
    )

print("=" * 60)
print()
