name: Build FLASHTOOL PRO PySide6 Windows EXE

on:
  push:
    branches:
      - main
      - master
  workflow_dispatch:

jobs:
  build-windows:
    runs-on: windows-latest

    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Setup Python 3.11
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Install dependensi (PySide6 & PyInstaller)
        run: |
          python -m pip install --upgrade pip
          pip install PySide6 pyinstaller

      - name: Build .exe dengan PyInstaller
        run: |
          pyinstaller --onefile --noconsole --name "FLASHTOOL_PRO_PySide6_v1.9.2" app_pyside6.py

      - name: Upload Artifact (.exe)
        uses: actions/upload-artifact@v4
        with:
          name: FLASHTOOL_PRO_PySide6_v1.9.2-Windows
          path: dist/FLASHTOOL_PRO_PySide6_v1.9.2.exe
          retention-days: 30