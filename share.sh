#!/usr/bin/env bash
# Puts your village online with a free Cloudflare link. Start the app first and set a password!
command -v cloudflared >/dev/null || brew install cloudflared
cloudflared tunnel --url http://localhost:8000
