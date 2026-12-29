@echo off
rem Open JARVIS to the internet. Only the e-mails in saved\allowed_mail.txt can enter.
rem Open start_dashboard.bat first, then this file. Close this window to go offline.
cd /d "%~dp0"
title JARVIS ONLINE
if not exist saved mkdir saved

where cloudflared >nul 2>nul
if errorlevel 1 (
  echo Please install cloudflared first:  winget install Cloudflare.cloudflared
  pause
  exit /b
)
if not exist saved\allowed_mail.txt (
  echo Who can enter? Type e-mails separated by commas, no spaces.
  set /p "NEW_MAIL=> "
  call echo %%NEW_MAIL%%> saved\allowed_mail.txt
)
set "MAIL="
set /p MAIL=<saved\allowed_mail.txt
if "%MAIL%"=="" (
  echo saved\allowed_mail.txt is empty. Not going online.
  pause
  exit /b
)
echo Allowed: %MAIL%
echo Open the link that ends with trycloudflare.com. The link changes every time.
cloudflared tunnel --url http://127.0.0.1:8000 --allowed-mail "%MAIL%"
pause
