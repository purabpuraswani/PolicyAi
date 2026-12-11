@echo off
cd /d "%~dp0"
call .venv\Scripts\activate.bat || goto fail
python -m streamlit run app.py --server.address localhost
if errorlevel 1 goto fail
exit /b 0
:fail
echo Launch failed. Run setup.bat and review the messages above.
pause
exit /b 1

