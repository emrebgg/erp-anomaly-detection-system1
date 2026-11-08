@echo off
chcp 65001 >nul
call "%~dp0Baslat.cmd" --port 8786 --data-dir "%USERPROFILE%\SatinalmaIncelemeToplanti" %*
