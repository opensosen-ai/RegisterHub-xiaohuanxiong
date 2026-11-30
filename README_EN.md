# RegisterHub-xiaohuanxiong

A workbench for Xiaohuanxiong (SenseTime Raccoon Work) phone-number registration and account export.

This project uses a local web console to acquire phone numbers through JCSMS, receive SMS codes, complete Xiaohuanxiong login/automatic registration, and export successful accounts in a JSON format that can be imported directly into [xiaohuanxiong2api](https://github.com/haoxinyu1/xiaohuanxiong2api).

## Features

- Xiaohuanxiong phone + SMS login; unregistered numbers are registered automatically
- JCSMS official and card-engine phone acquisition
- Automatic fallback when a card merchant goes offline
- A fresh `BrowserContext` for every registration; continuous runs never inherit cookies, localStorage, or login state
- Automatic account JSON export after successful registration
- Phone numbers are released on success, failure, and task cancellation
- Real-time registration logs in the web console
- One-click JSON download on the account assets page

## Quick deployment

### Windows (recommended)

```bat
git clone https://github.com/opensosen-ai/RegisterHub-xiaohuanxiong.git
cd RegisterHub-xiaohuanxiong
py -3 -m pip install -r requirements.txt
py -3 -m playwright install chromium
run_web.bat
```

### Linux / macOS

```bash
git clone https://github.com/opensosen-ai/RegisterHub-xiaohuanxiong.git
cd RegisterHub-xiaohuanxiong
python3 -m pip install -r requirements.txt
python3 -m playwright install chromium
chmod +x run_web.sh
./run_web.sh
```

Open:

```text
http://127.0.0.1:18886
```

Run the environment check first:

```bash
python main.py doctor
```

`run_web.bat` / `run_web.sh` initialize `config.json` from `config.example.json`.

## Recommended resources and invite codes

### JCSMS

Registration invite:

<https://www.jcsms.cc/index/index/reg?invite_code=NK6EG7YK>

Invite code:

```text
NK6EG7YK
```

After registration, create `fcToken` on the "My Token" page and paste it into the Xiaohuanxiong console.

### Relay station

<https://newapi.opensosen.com/sign-up?aff=fNkM>

- Domestic models: 0.2x rate, no peak/off-peak pricing
- GPT native models: 0.1x, no degradation
- Public invoices accepted, no tax point

## Registration workflow

1. Start the web workbench and open **Xiaohuanxiong Registration** at the top of the left sidebar.
2. Enter the JCSMS `fcToken`.
3. Select the card engine `getCardEnginePhone`.
4. Enter project ID `70973` and card ID `1031208`.
5. Set the continuous registration count as needed; each account gets its own browser context.
6. Click **Check API configuration** to verify balance and merchant status.
7. Click **Save and start registration** and watch the live log.
8. After success, open **Account Assets** and click **Download Xiaohuanxiong JSON**, or use `results/xiaohuanxiong_accounts.json` directly.

### Console fields

| Field | Description |
|---|---|
| Phone | Optional; leave empty to acquire a number through JCSMS |
| SMS code | Optional; leave empty for automatic JCSMS polling |
| JCSMS fcToken | JCSMS user token |
| Phone engine | Card engine or official engine |
| Project ID | Default `70973` |
| Card ID | Default `1031208`; automatically falls back to another available merchant |
| Continuous count | Number of accounts to register in this run |
| Headless | Run without a visible Chrome window |

## Account export

After registration:

- `results/xiaohuanxiong/<uid>.json`: one account record
- `results/xiaohuanxiong_account.json`: latest account
- `results/xiaohuanxiong_accounts.json`: all accounts

Import file format:

```json
{
  "accounts": [
    {
      "id": "user-<user_id>",
      "name": "Xiaohuanxiong-1",
      "user_id": "<user_id>",
      "access_token": "eyJhbGci...",
      "refresh_token": "",
      "expires_at": 1798544227000,
      "enabled": true,
      "priority": 100,
      "last_refresh_at": 0,
      "cooldown_until": 0,
      "last_error": ""
    }
  ]
}
```

Import into xiaohuanxiong2api:

```bash
cp results/xiaohuanxiong_accounts.json <xiaohuanxiong2api>/data/accounts.json
```

If the target file already contains accounts, merge the `accounts` arrays.

## Phone release

Every acquired number is written to:

```text
results/jcsms_leases.json
```

Registration success, failure, and task cancellation all release the number through JCSMS; leases left by hard-killed tasks are released on the next web task start/stop.

## Project layout

```text
RegisterHub-xiaohuanxiong/
├── core/
│   ├── runner.py             # Per-account isolated BrowserContext
│   ├── exporter.py           # xiaohuanxiong2api JSON export
│   ├── sms_jcsms.py          # JCSMS API client
│   ├── sms_leases.py         # Phone lease registry
│   └── ...
├── sites/
│   └── xiaohuanxiong.py      # Xiaohuanxiong registration adapter
├── web/
│   ├── server.py
│   ├── static/xiaohuanxiong.html
│   └── static/xiaohuanxiong-integration.js
├── config.example.json
├── main.py
└── run_web.bat / run_web.sh
```

## Configuration

```json
{
  "jcsms": {
    "token": "encrypted fcToken",
    "base_url": "https://www.jcsms.cc",
    "engine": "card",
    "project_id": 70973,
    "code_id": 1031208,
    "project_name": "SenseTime"
  }
}
```

The token is encrypted with Windows DPAPI or Linux localv1; the console only displays a masked value.

## Tests

```bash
pytest tests/ -q
```

## License

Apache License 2.0. See [LICENSE](LICENSE).
