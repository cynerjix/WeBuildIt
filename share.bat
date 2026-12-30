@echo off
REM Puts your village online with a free Cloudflare link (https://something.trycloudflare.com)
REM Start the app first (start.bat) and SET A PASSWORD in config.json!
where cloudflared >nul 2>nul || winget install --id Cloudflare.cloudflared -e
cloudflared tunnel --url http://localhost:8000
