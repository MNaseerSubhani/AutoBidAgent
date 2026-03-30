## AutoBidAgent (systemd) setup

1. Create a secrets file:
   - `deploy/.env`
2. Add required environment variables to `deploy/.env`:
   - `FREELANCER_TOKEN`
   - `GOOGLE_API_KEY`
   - (optional) `AUTO_BID=true` to enable placing bids automatically
3. Enable and start the service:
   - `sudo systemctl daemon-reload`
   - `sudo systemctl enable --now autobidagent.service`

Local dashboard:
- Open `dashboard.html` in your browser after the agent runs.

