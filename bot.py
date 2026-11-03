import http.cookiejar
import json
import os
import re
import ssl
import urllib.request

# Nastavení
STIS_URL = "https://stis.ping-pong.cz/hrac-86643/svaz-420202/rocnik-2026/soutez-6515"
WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK") or "https://discord.com/api/webhooks/1566491001957392444/Ai8bX7tzmH5TW51XWDoCN-hTxAMmAY9vISzaqGyDOjYE1dtIgx8Q5rwNvFrpUtElWfsW"
FILE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "str.txt")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "cs-CZ,cs;q=0.9,en;q=0.8",
}

# SSL kontext
ssl_ctx = ssl.create_default_context()
ssl_ctx.check_hostname = False
ssl_ctx.verify_mode = ssl.CERT_NONE

# 1. Načtení starého ratingu ze souboru
old_rating = ""
if os.path.exists(FILE_PATH):
    with open(FILE_PATH, "r", encoding="utf-8") as f:
        old_rating = f.read().strip()

# 2. Stažení stránky (2 requesty: první nastaví cookie, druhý vrátí plné HTML)
cj = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(
    urllib.request.HTTPSHandler(context=ssl_ctx),
    urllib.request.HTTPCookieProcessor(cj)
)
opener.open(urllib.request.Request(STIS_URL, headers=HEADERS))
html = opener.open(urllib.request.Request(STIS_URL + "?nuser=1", headers=HEADERS)).read().decode("utf-8", errors="replace")

# 3. Vyhledání ratingu
match = re.search(r"STR:\s*(\d+)", html)
if not match:
    exit("Rating nebyl na stránce nalezen.")

new_rating = match.group(1)

# 4. Porovnání a akce
if new_rating != old_rating:
    payload = {"content": f"🏓 Změna STR ratingu! Nové STR: **{new_rating}** (původní: {old_rating if old_rating else 'neznámé'})"}
    data = json.dumps(payload).encode("utf-8")
    req_discord = urllib.request.Request(
        WEBHOOK_URL, data=data,
        headers={"Content-Type": "application/json", "User-Agent": "DiscordBot (https://github.com, 1.0)"}
    )
    opener.open(req_discord)
    print(f"Discord notifikace odeslána: {old_rating} -> {new_rating}")

    with open(FILE_PATH, "w", encoding="utf-8") as f:
        f.write(new_rating)
else:
    print(f"Rating se nezměnil: {new_rating}")
