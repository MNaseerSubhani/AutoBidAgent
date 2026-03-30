## AutoBidAgent (systemd) setup

1. Create a secrets file:
   - `deploy/.env`
2. Add required environment variables to `deploy/.env`:
   - `FREELANCER_TOKEN`
   - `GOOGLE_API_KEY`
   - (optional) `AUTO_BID=true` to enable placing bids automatically
3. Install Python dependencies into your conda env (the unit runs under `-n autobid`):
   - `conda run -n autobid python3.10 -m pip install -r requirements.txt`
4. Enable and start the service:
   - `sudo systemctl daemon-reload`
   - `sudo cp deploy/autobidagent.service /etc/systemd/system/autobidagent.service`
   - `sudo systemctl enable --now autobidagent.service`
   
If the first start takes a while, check logs:
- `systemctl status autobidagent.service`
- `journalctl -u autobidagent.service -n 200 --no-pager -o cat`

Local dashboard:
- Open `dashboard.html` in your browser after the agent runs.

