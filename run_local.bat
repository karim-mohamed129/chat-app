@echo off
cd /d "%~dp0"
start "NovaTalk Adam" python server.py
ping 127.0.0.1 -n 2 >nul
start "NovaTalk Karim" python Client.py
