@echo off
rem Open the dashboard. Starts the local AI first if it is not running yet.
cd /d "%~dp0"
title Deep Learning ENG39 4206 - JARVIS
curl -s -o nul http://127.0.0.1:11434 || start "JARVIS AI" /min start_ai.bat
python 4_Dashboard.py
pause
