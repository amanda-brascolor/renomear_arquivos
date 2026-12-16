@echo off
rem Dois cliques: escolhe a pasta do mes e renomeia os documentos (copias em _RENOMEADOS).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0executar.ps1"
