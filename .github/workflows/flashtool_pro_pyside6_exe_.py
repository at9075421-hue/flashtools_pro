"""
FLASHTOOL PRO v1.9.2 - Desktop App (Framework UI: PySide6)
Eksekusi langsung adb.exe / fastboot.exe dengan worker thread (QThread)
untuk mencegah UI freeze saat flashing STB.

Install dependensi:
    pip install PySide6 pyinstaller

Build menjadi .exe:
    pyinstaller --onefile --noconsole --name "FLASHTOOL_PRO_PySide6_v1.9.2" app_pyside6.py
"""

import os
import sys
import subprocess
from datetime import datetime
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QPushButton,
    QLabel,
    QTextEdit,
    QProgressBar,
    QRadioButton,
    QButtonGroup,
    QFrame,
)


def find_tool(tool_name: str) -> str:
    """Mencari adb.exe / fastboot.exe di folder aplikasi atau PATH sistem."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    local_bin = os.path.join(base_dir, "bin", tool_name)
    if os.path.exists(local_bin):
        return local_bin
    local_root = os.path.join(base_dir, tool_name)
    if os.path.exists(local_root):
        return local_root
    return tool_name


# Daftar 11 Langkah & Perintah fastboot.exe
FLASH_STEPS = [
    {
        "id": 1,
        "code": "01. AUTO-CATCH",
        "commands": [
            ["fastboot.exe", "devices"],
            ["fastboot.exe", "reboot", "bootloader"],
            ["fastboot.exe", "flashing", "unlock"],
            ["fastboot.exe", "flashing", "unlock_critical"],
        ],
    },
    {
        "id": 2,
        "code": "02. MEM DTB",
        "commands": [
            ["fastboot.exe", "flash", "dtb", "dtb.img"],
        ],
    },
    {
        "id": 3,
        "code": "03. DISK INIT",
        # step_03_disk_init menyambungkan langsung ke sub-aksi Kernel Init & ENV + WIPE
        "commands": [],
        "hook": "step_03_disk_init",
    },
    {
        "id": 4,
        "code": "04. BOOT",
        "commands": [
            ["fastboot.exe", "flash", "boot", "boot.img"],
        ],
    },
    {
        "id": 5,
        "code": "05. DTBO IMG",
        "commands": [
            ["fastboot.exe", "flash", "dtbo", "dtbo.img"],
        ],
    },
    {
        "id": 6,
        "code": "06. LOGO",
        "commands": [
            ["fastboot.exe", "flash", "logo", "logo.img"],
        ],
    },
    {
        "id": 7,
        "code": "07. RECOVERY",
        "commands": [
            ["fastboot.exe", "flash", "recovery", "recovery.img"],
        ],
    },
    {
        "id": 8,
        "code": "08. VBMETA",
        "commands": [
            ["fastboot.exe", "flash", "vbmeta", "vbmeta.img"],
        ],
    },
    {
        "id": 9,
        "code": "09. ENV + WIPE",
        "commands": [
            ["fastboot.exe", "flash", "env", "env.img"],
            ["fastboot.exe", "erase", "metadata"],
            ["fastboot.exe", "erase", "userdata"],
            ["fastboot.exe", "erase", "cache"],
        ],
    },
    {
        "id": 10,
        "code": "10. SYSTEM",
        "commands": [
            ["fastboot.exe", "flash", "super", "super.img"],
        ],
    },
    {
        "id": 11,
        "code": "11. FINISH OK",
        "commands": [
            ["fastboot.exe", "flashing", "unlock"],
            ["fastboot.exe", "flashing", "unlock_critical"],
            ["fastboot.exe", "reboot"],
        ],
    },
]


class FlashWorker(QThread):
    """Worker thread untuk menjalankan adb.exe / fastboot.exe tanpa membekukan UI PySide6."""

    log_signal = Signal(str)
    step_signal = Signal(int, str)  # (index 0-based, status: 'running'|'done'|'error')
    progress_signal = Signal(int, str)
    finished_signal = Signal(bool, str)

    def __init__(self, mode: str, stb_model: str, firmware_dir: str = "firmware"):
        super().__init__()
        self.mode = mode
        self.stb_model = stb_model
        self.firmware_dir = firmware_dir
        self._stop_requested = False

    def request_stop(self):
        self._stop_requested = True

    def _run_cmd(self, cmd_list: list[str]) -> bool:
        """Menjalankan satu perintah adb.exe atau fastboot.exe."""
        tool = find_tool(cmd_list[0])
        args = [tool]
        for arg in cmd_list[1:]:
            if arg.endswith(".img"):
                img_path = os.path.join(self.firmware_dir, arg)
                args.append(img_path if os.path.exists(img_path) else arg)
            else:
                args.append(arg)

        self.log_signal.emit(f"$ {' '.join(args)}")
        try:
            creation_flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            proc = subprocess.Popen(
                args,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                creationflags=creation_flags,
            )
            if proc.stdout:
                for line in proc.stdout:
                    if self._stop_requested:
                        proc.terminate()
                        self.log_signal.emit("[WARN] Proses dihentikan oleh pengguna.")
                        return False
                    text = line.strip()
                    if text:
                        self.log_signal.emit(f"  {text}")
            proc.wait()
            if proc.returncode != 0:
                self.log_signal.emit(f"[ERROR] Return code: {proc.returncode}")
                return False
            return True
        except FileNotFoundError:
            self.log_signal.emit(f"[ERROR] Tool tidak ditemukan: {tool} (taruh di folder ./bin/ atau PATH).")
            return False
        except Exception as exc:
            self.log_signal.emit(f"[ERROR] {exc}")
            return False

    def step_03_disk_init(self) -> bool:
        """
        Menyambungkan [03. DISK INIT] langsung dengan worker STEP 1: KERNEL INIT
        dan dilanjutkan ke ENV + WIPE sesuai konfigurasi aplikasi .exe.
        """
        self.log_signal.emit("[STEP 03] step_03_disk_init dipanggil -> sinkronisasi STEP 1: KERNEL INIT & ENV + WIPE")
        # 1. Validasi perangkat & siapkan partisi bootloader (bagian Kernel Init)
        if not self._run_cmd(["fastboot.exe", "getvar", "all"]):
            self.log_signal.emit("[INFO] Melanjutkan ke ENV + WIPE...")

        # 2. Eksekusi ENV + WIPE langsung dari worker
        env_wipe_step = FLASH_STEPS[8]  # index 8 = 09. ENV + WIPE
        for cmd in env_wipe_step["commands"]:
            if self._stop_requested:
                return False
            self._run_cmd(cmd)
        self.log_signal.emit("[OK] step_03_disk_init + ENV + WIPE selesai.")
        return True

    def run(self):
        self.log_signal.emit(f"=== MULAI {self.mode} [{self.stb_model}] ===")

        if self.mode == "RECONNECT":
            self._run_cmd(["adb.exe", "devices"])
            self._run_cmd(["fastboot.exe", "devices"])
            self.progress_signal.emit(100, "Koneksi ulang selesai.")
            self.finished_signal.emit(True, "RECONNECT selesai.")
            return

        if self.mode == "RESET":
            env_wipe = FLASH_STEPS[8]["commands"]
            for idx, cmd in enumerate(env_wipe):
                if self._stop_requested:
                    self.finished_signal.emit(False, "Dihentikan.")
                    return
                self._run_cmd(cmd)
                self.progress_signal.emit(int(((idx + 1) / (len(env_wipe) + 1)) * 100), "Reset data & cache...")
            self._run_cmd(["fastboot.exe", "reboot"])
            self.progress_signal.emit(100, "Reset & Reboot selesai.")
            self.finished_signal.emit(True, "RESET & REBOOT selesai.")
            return

        # Pemetaan range langkah
        if self.mode == "STEP1":
            indices = list(range(0, 8))   # 01 - 08 (Kernel Init)
        elif self.mode == "STEP2":
            indices = list(range(8, 11))  # 09 - 11 (ENV+WIPE, SYSTEM, FINISH OK)
        else:
            indices = list(range(0, 11))  # FULL DEPLOYMENT (01 - 11)

        total = len(indices)
        for pos, step_idx in enumerate(indices):
            if self._stop_requested:
                self.step_signal.emit(step_idx, "error")
                self.finished_signal.emit(False, "Proses dihentikan.")
                return

            step = FLASH_STEPS[step_idx]
            self.step_signal.emit(step_idx, "running")
            pct = int(((pos) / total) * 100)
            self.progress_signal.emit(pct, f"Menjalankan {step['code']}...")

            if step.get("hook") == "step_03_disk_init":
                ok = self.step_03_disk_init()
            else:
                ok = True
                for cmd in step["commands"]:
                    if not self._run_cmd(cmd):
                        ok = False
                        break

            self.step_signal.emit(step_idx, "done" if ok else "error")
            self.progress_signal.emit(int(((pos + 1) / total) * 100), f"Selesai {step['code']}")

        self.finished_signal.emit(True, f"{self.mode} selesai.")


class FlashtoolWindow(QMainWindow):
    """Jendela Utama FLASHTOOL PRO v1.9.2 berbasis PySide6."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("FLASHTOOL PRO v1.9.2 — PySide6 Edition (ZTE B860H V5 & FiberHome HG680 FJ)")
        self.resize(1240, 740)
        self.stb_model = "B860H V5"
        self.worker: FlashWorker | None = None
        self.step_labels: list[QLabel] = []
        self._build_ui()

    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        main_layout = QHBoxLayout(root)

        # Panel Kiri: Kontrol
        left_panel = QVBoxLayout()
        title = QLabel("FLASHTOOL PRO v1.9.2\nFramework UI: PySide6")
        title.setStyleSheet("font-weight: bold; font-size: 16px; color: #f59e0b;")
        left_panel.addWidget(title)

        # Pilih STB
        stb_row = QHBoxLayout()
        self.btn_b860 = QPushButton("B860H V5")
        self.btn_hg680 = QPushButton("HG680 FJ")
        self.btn_b860.clicked.connect(lambda: self._select_stb("B860H V5"))
        self.btn_hg680.clicked.connect(lambda: self._select_stb("HG680 FJ"))
        stb_row.addWidget(self.btn_b860)
        stb_row.addWidget(self.btn_hg680)
        left_panel.addLayout(stb_row)

        # Opsi Proses
        self.mode_group = QButtonGroup(self)
        modes = [
            ("STEP1", "STEP 1: KERNEL INIT (01 - 08 + step_03_disk_init)"),
            ("STEP2", "STEP 2: ENV + WIPE & SYSTEM (09 - 11)"),
            ("FULL", "FULL DEPLOYMENT (1x Click: 01 - 11)"),
            ("RECONNECT", "KONEKSI ULANG (adb / fastboot devices)"),
            ("RESET", "RESET & REBOOT (erase + reboot)"),
        ]
        for idx, (val, label) in enumerate(modes):
            rb = QRadioButton(label)
            rb.setProperty("mode_val", val)
            if val == "FULL":
                rb.setChecked(True)
            self.mode_group.addButton(rb, idx)
            left_panel.addWidget(rb)

        # Tombol Eksekusi
        btn_row = QHBoxLayout()
        self.btn_start = QPushButton("MULAI PROSES")
        self.btn_stop = QPushButton("STOP")
        self.btn_stop.setEnabled(False)
        self.btn_start.clicked.connect(self._start_process)
        self.btn_stop.clicked.connect(self._stop_process)
        btn_row.addWidget(self.btn_start)
        btn_row.addWidget(self.btn_stop)
        left_panel.addLayout(btn_row)

        left_panel.addStretch()
        main_layout.addLayout(left_panel, 1)

        # Panel Kanan: Grid 11 Langkah + Progress + Log
        right_panel = QVBoxLayout()
        grid = QGridLayout()
        for idx, step in enumerate(FLASH_STEPS):
            lbl = QLabel(step["code"])
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setFrameShape(QFrame.Box)
            lbl.setStyleSheet("padding: 8px; background: #1e293b; color: #cbd5e1; border-radius: 4px;")
            self.step_labels.append(lbl)
            grid.addWidget(lbl, idx // 4, idx % 4)
        right_panel.addLayout(grid)

        self.progress = QProgressBar()
        self.progress.setValue(0)
        right_panel.addWidget(self.progress)

        self.console = QTextEdit()
        self.console.setReadOnly(True)
        self.console.setStyleSheet("background: #0a0f1c; color: #e2e8f0; font-family: Consolas;")
        right_panel.addWidget(self.console, 1)

        main_layout.addLayout(right_panel, 2)

    def _select_stb(self, model: str):
        self.stb_model = model
        self._append_log(f"[TARGET] STB dipilih: {model}")

    def _append_log(self, text: str):
        ts = datetime.now().strftime("%H:%M:%S")
        self.console.append(f"[{ts}] {text}")

    def _update_step_style(self, idx: int, status: str):
        colors = {
            "running": "background: #f59e0b; color: #020617; font-weight: bold;",
            "done": "background: #059669; color: #ffffff; font-weight: bold;",
            "error": "background: #dc2626; color: #ffffff; font-weight: bold;",
        }
        style = colors.get(status, "background: #1e293b; color: #cbd5e1;")
        self.step_labels[idx].setStyleSheet(f"padding: 8px; border-radius: 4px; {style}")

    def _start_process(self):
        checked = self.mode_group.checkedButton()
        mode = checked.property("mode_val") if checked else "FULL"
        self.btn_start.setEnabled(False)
        self.btn_stop.setEnabled(True)

        self.worker = FlashWorker(mode=mode, stb_model=self.stb_model)
        self.worker.log_signal.connect(self._append_log)
        self.worker.step_signal.connect(self._update_step_style)
        self.worker.progress_signal.connect(lambda v, _: self.progress.setValue(v))
        self.worker.finished_signal.connect(self._on_finished)
        self.worker.start()

    def _stop_process(self):
        if self.worker:
            self.worker.request_stop()

    def _on_finished(self, ok: bool, msg: str):
        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self._append_log(f"[{'OK' if ok else 'WARN'}] {msg}")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = FlashtoolWindow()
    win.show()
    sys.exit(app.exec())