@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" py -3.14 -m venv .venv
if errorlevel 1 goto fail
call .venv\Scripts\activate.bat
python -m pip install -r requirements.txt || goto fail
python scripts\seed_dataset.py || goto fail
python scripts\generate_demo_pdfs.py || goto fail
echo Setup finished. Check data\dataset_manifest.json for individual download results.
echo Configure POLICYAI_ADMIN_PASSWORD in .env to enable administration.
exit /b 0
:fail
echo Setup failed. Review the error above.
pause
exit /b 1

