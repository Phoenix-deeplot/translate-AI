$ErrorActionPreference = "Stop"

Write-Host "1. Building frontend..."
Push-Location frontend
npm run build
Pop-Location

Write-Host "2. Packaging desktop app with PyInstaller..."
Push-Location backend
.\.venv\Scripts\pyinstaller.exe `
  --noconfirm `
  --clean `
  --windowed `
  --onedir `
  --name "知树翻译" `
  --add-data "..\frontend\dist;frontend\dist" `
  --add-data "..\config.yaml;." `
  --add-data "..\data\reading_engine.db;data" `
  --collect-data wordfreq `
  --collect-data simplemma `
  --collect-all webview `
  --collect-all llama_cpp `
  --hidden-import uvicorn.logging `
  --hidden-import uvicorn.loops.auto `
  --hidden-import uvicorn.protocols.http.auto `
  --hidden-import uvicorn.lifespan.on `
  desktop_app.py
Pop-Location

Write-Host "3. Desktop build complete: backend\dist\知树翻译\知树翻译.exe"
