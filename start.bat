@echo off
chcp 65001 >nul
title 核聚变RAG系统
cd /d "%~dp0"

echo ========================================
echo   核聚变 RAG 系统 - 一键启动
echo ========================================
echo.

:: 允许 PowerShell 执行脚本（当前进程）
powershell -ExecutionPolicy Bypass -File "%~dp0start.ps1"
pause
