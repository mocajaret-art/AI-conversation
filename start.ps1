param(
    [switch]$NoBrowser
)

$ProjectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectDir

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  核聚变 RAG 系统 - 一键启动" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# ── 1. 启动 PostgreSQL ──
Write-Host "[1/3] 检查 PostgreSQL 容器..." -ForegroundColor Yellow
$pgRunning = docker compose ps --services --filter "status=running" 2>$null
if ($pgRunning -match "postgres") {
    Write-Host "  ✓ PostgreSQL 已在运行" -ForegroundColor Green
} else {
    Write-Host "  → 启动 PostgreSQL..." -ForegroundColor Yellow
    docker compose up -d 2>&1 | Out-Null
    if ($LASTEXITCODE -eq 0) {
        Write-Host "  ✓ PostgreSQL 已启动" -ForegroundColor Green
    } else {
        Write-Host "  ⚠ PostgreSQL 启动失败，请手动 docker compose up -d" -ForegroundColor Red
    }
}

# ── 2. 查找空闲端口 ──
Write-Host "[2/3] 检测空闲端口..." -ForegroundColor Yellow
$port = 8000
for ($i = 8000; $i -le 8009; $i++) {
    $inUse = netstat -an 2>$null | Select-String "127.0.0.1:$i"
    if (-not $inUse) {
        $port = $i
        break
    }
}
if ($port -ne 8000) {
    Write-Host "  → 端口 8000 被占用，使用 ${port}" -ForegroundColor Yellow
}
Write-Host "  ✓ 端口 ${port} 可用" -ForegroundColor Green

# ── 3. 启动 FastAPI ──
Write-Host "[3/3] 启动 FastAPI 服务..." -ForegroundColor Yellow

# 用 Start-Process 后台启动，捕获输出到日志
$logFile = Join-Path $ProjectDir "server.log"
$serverProcess = Start-Process powershell -WindowStyle Hidden -ArgumentList @(
    "-NoLogo", "-NoProfile", "-Command",
    "python '$ProjectDir\main.py' 2>&1 | Out-File '$logFile' -Encoding UTF8"
) -PassThru

# 等待服务就绪（最多 15 秒）
$ready = $false
for ($wait = 0; $wait -lt 15; $wait++) {
    Start-Sleep 1
    try {
        $response = Invoke-WebRequest -Uri "http://127.0.0.1:${port}/status" -UseBasicParsing -TimeoutSec 2
        if ($response.StatusCode -eq 200) {
            $ready = $true
            break
        }
    } catch {}
}

if (-not $ready) {
    # 可能用了别的端口，从日志里找
    Start-Sleep 2
    if (Test-Path $logFile) {
        $log = Get-Content $logFile -Raw
        $m = [regex]::Match($log, "Uvicorn running on http://127\.0\.0\.1:(\d+)")
        if ($m.Success) {
            $port = [int]$m.Groups[1].Value
            $ready = $true
        }
    }
}

if ($ready) {
    $url = "http://127.0.0.1:${port}"
    Write-Host "  ✓ FastAPI 已启动 → ${url}" -ForegroundColor Green
    Write-Host ""
    Write-Host "========================================" -ForegroundColor Cyan
    Write-Host " 服务 running!" -ForegroundColor Green
    Write-Host "  本地访问:  ${url}" -ForegroundColor White
    Write-Host "  API 状态:  ${url}/status" -ForegroundColor White
    Write-Host "  聊天历史:  ${url}/history/sessions" -ForegroundColor White
    Write-Host "========================================" -ForegroundColor Cyan
    Write-Host ""

    # ── 打开浏览器 ──
    if (-not $NoBrowser) {
        Write-Host "→ 正在打开浏览器..." -ForegroundColor Yellow
        Start-Process $url
    }

    Write-Host "按 Ctrl+C 停止服务并退出" -ForegroundColor Gray
    Write-Host ""

    # 保持脚本运行，监听退出
    try {
        while ($true) {
            Start-Sleep 1
            if (-not (Get-Process -Id $serverProcess.Id -ErrorAction SilentlyContinue)) {
                Write-Host "`n服务进程已退出" -ForegroundColor Red
                break
            }
        }
    } finally {
        # 退出时清理
        if (Get-Process -Id $serverProcess.Id -ErrorAction SilentlyContinue) {
            Stop-Process -Id $serverProcess.Id -Force
        }
        Write-Host "`n服务已停止" -ForegroundColor Yellow
    }
} else {
    Write-Host "  ✗ FastAPI 启动失败，查看 server.log 获取详情" -ForegroundColor Red
    if (Test-Path $logFile) {
        Write-Host "最后 10 行日志:" -ForegroundColor Gray
        Get-Content $logFile -Tail 10 -ErrorAction SilentlyContinue
    }
}
