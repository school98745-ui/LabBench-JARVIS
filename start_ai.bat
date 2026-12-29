@echo off
rem Start the local AI. Keep this window open while using 1_Chat.py
rem If you installed Ollama normally, the AI already runs by itself and you can skip this file.
set "AI_DIR=D:\deep pro\ai"
set OLLAMA_NO_CLOUD=1
if exist "%AI_DIR%\ollama.exe" (
  set "OLLAMA_MODELS=%AI_DIR%\models"
  "%AI_DIR%\ollama.exe" serve
) else (
  ollama serve
)
pause
