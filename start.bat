@echo off
title CreatorKit - AI Creator Studio
cd /d "%~dp0"
echo Starting CreatorKit on http://localhost:8765 ...
start "" http://localhost:8765
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8765 --reload
pause
