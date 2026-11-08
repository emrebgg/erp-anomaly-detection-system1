@echo off
chcp 65001 >nul
call "%~dp0Durdur.cmd" --port 8786 --data-dir "%USERPROFILE%\SatinalmaIncelemeToplanti" %*
