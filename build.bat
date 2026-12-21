@echo off
chcp 65001 >nul
title Masaüstü Duvar Saati - EXE Oluşturucu

echo [1/3] Gerekli paketler kuruluyor...
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
if errorlevel 1 goto error

echo [2/3] Windows uygulaması derleniyor...
py -m PyInstaller --noconfirm --clean --onefile --windowed --name MasaustuDuvarSaati main.py
if errorlevel 1 goto error

echo [3/3] Tamamlandi.
echo EXE dosyasi: dist\MasaustuDuvarSaati.exe
pause
exit /b 0

:error
echo Bir hata olustu. Python 3.10 veya daha yenisinin kurulu oldugunu kontrol edin.
pause
exit /b 1
