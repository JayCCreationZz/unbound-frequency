@echo off
cd /d %~dp0
python -m pip install -r requirements.txt || exit /b 1
python branding.py || exit /b 1
python -m PyInstaller --noconfirm --clean hq.spec || exit /b 1
echo Built dist\Unbound-Frequency-HQ.exe
