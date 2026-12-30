"""
FLASHTOOL PRO v1.9.2 - Desktop Launcher (.exe ready)
Membungkus frontend flashtool_pro.html ke jendela aplikasi Windows native
menggunakan pywebview dan menyediakan bridge API untuk akses sistem lokal.

Cara install dependensi:
    pip install pywebview pyinstaller

Cara build menjadi .exe (1 file tanpa jendela konsol):
    pyinstaller --onefile --noconsole --name "FLASHTOOL_PRO_v1.9.2" ^
        --add-data "flashtool_pro.html;." app.py
"""

import os
import sys
import json
import subprocess
from datetime import datetime
import webview


def get_resource_path(filename: str) -> str:
    """Mendapatkan path absolut file resource, kompatibel saat dibuild PyInstaller."""
    if hasattr(sys, "_MEIPASS"):
        base_path = sys._MEIPASS
    else:
        base_path = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_path, filename)


class FlashtoolAPI:
    """Bridge API yang bisa dipanggil dari JavaScript melalui window.pywebview.api."""

    def get_system_info(self) -> dict:
        """Mengembalikan info sistem dasar untuk ditampilkan di konsol."""
        return {
            "os": sys.platform,
            "python": sys.version.split()[0],
            "app_version": "1.9.2",
            "ui_framework": "PySide6 / pywebview bridge",
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

    def run_adb_fastboot(self, tool: str, args: list) -> dict:
        """Menjalankan adb.exe atau fastboot.exe secara langsung dari backend."""
        try:
            cmd = [tool] + list(args)
            creation_flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            res = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=120,
                creationflags=creation_flags,
            )
            return {
                "ok": res.returncode == 0,
                "returncode": res.returncode,
                "stdout": res.stdout.strip(),
                "stderr": res.stderr.strip(),
                "cmd": " ".join(cmd),
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc), "cmd": f"{tool} {' '.join(args)}"}

    def run_step_03_disk_init(self) -> dict:
        """Menyambungkan step_03_disk_init langsung dengan STEP 1: KERNEL INIT & ENV + WIPE."""
        logs = []
        cmds = [
            ("fastboot.exe", ["getvar", "all"]),
            ("fastboot.exe", ["flash", "env", "env.img"]),
            ("fastboot.exe", ["erase", "metadata"]),
            ("fastboot.exe", ["erase", "userdata"]),
            ("fastboot.exe", ["erase", "cache"]),
        ]
        for tool, args in cmds:
            result = self.run_adb_fastboot(tool, args)
            logs.append(result)
        return {"ok": True, "logs": logs}

        }

    def scan_usb_ports(self) -> dict:
        """Memindai status port USB/COM yang terhubung (menggunakan pyserial bila tersedia)."""
        try:
            import serial.tools.list_ports
            ports = [
                {"device": p.device, "desc": p.description}
                for p in serial.tools.list_ports.comports()
            ]
            return {"ok": True, "ports": ports, "count": len(ports)}
        except ImportError:
            # Fallback jika pyserial belum diinstall
            return {
                "ok": True,
                "ports": [],
                "count": 0,
                "note": "pyserial belum terpasang (pip install pyserial)",
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc), "ports": [], "count": 0}

    def save_log_file(self, stb_model: str, content: str) -> dict:
        """Menyimpan log konsol langsung ke folder Documents pengguna."""
        try:
            docs_dir = os.path.join(os.path.expanduser("~"), "Documents", "FlashtoolLogs")
            os.makedirs(docs_dir, exist_ok=True)
            safe_model = stb_model.replace(" ", "_")
            filename = f"FLASHTOOL_LOG_{safe_model}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
            filepath = os.path.join(docs_dir, filename)
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(content)
            return {"ok": True, "path": filepath}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}


def main():
    html_path = get_resource_path("flashtool_pro.html")
    if not os.path.exists(html_path):
        raise FileNotFoundError(f"File frontend tidak ditemukan: {html_path}")

    api = FlashtoolAPI()

    # Buat jendela desktop native yang responsif
    window = webview.create_window(
        title="FLASHTOOL PRO v1.9.2 — ZTE B860H V5 & FiberHome HG680 FJ",
        url=f"file:///{html_path.replace(os.sep, '/')}",
        js_api=api,
        width=1360,
        height=820,
        min_size=(1024, 680),
        background_color="#070d19",
    )

    # Jalankan aplikasi (gunakan Edge WebView2 pada Windows secara otomatis)
    webview.start(debug=False)


if __name__ == "__main__":
    main()