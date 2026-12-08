import http.cookiejar
import json
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.request

STIS_HOME = "https://stis.ping-pong.cz/"
STIS_URL = os.environ.get(
    "STIS_URL",
    "https://stis.ping-pong.cz/hrac-86643/svaz-420202/rocnik-2026/soutez-6515",
)
WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK") or (
    "https://discord.com/api/webhooks/1566491001957392444/"
    "Ai8bX7tzmH5TW51XWDoCN-hTxAMmAY9vISzaqGyDOjYE1dtIgx8Q5rwNvFrpUtElWfsW"
)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATE_PATH = os.path.join(BASE_DIR, "str.txt")
POLL_SECONDS = int(os.environ.get("POLL_SECONDS", "60"))
LOOP = "--loop" in sys.argv or os.environ.get("LOOP", "").strip() in {"1", "true", "yes"}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "cs-CZ,cs;q=0.9,en;q=0.8",
}

ssl_ctx = ssl.create_default_context()
ssl_ctx.check_hostname = False
ssl_ctx.verify_mode = ssl.CERT_NONE


def load_state():
    if not os.path.exists(STATE_PATH):
        return {}
    raw = open(STATE_PATH, "r", encoding="utf-8").read().strip()
    if not raw:
        return {}
    if raw.startswith("{"):
        try:
            data = json.loads(raw)
            return {k: str(v) for k, v in data.items()}
        except json.JSONDecodeError:
            return {}
    return {"str": raw}


def save_state(state):
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        f.write(json.dumps(state, ensure_ascii=False) + "\n")


def fetch_html():
    cj = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(
        urllib.request.HTTPSHandler(context=ssl_ctx),
        urllib.request.HTTPCookieProcessor(cj),
    )

    def get(url, referer=None):
        headers = dict(HEADERS)
        if referer:
            headers["Referer"] = referer
        return opener.open(urllib.request.Request(url, headers=headers), timeout=30)

    get(STIS_HOME)
    get(STIS_URL, referer=STIS_HOME)
    html = get(STIS_URL + "?nuser=1", referer=STIS_URL).read().decode("utf-8", errors="replace")
    if not re.search(r"STR:\s*\d+", html):
        raise RuntimeError("STR rating nebyl na stránce nalezen.")
    return html


def parse_ratings(html):
    heading = re.search(r"<h4[^>]*>\s*<b>\s*STR:\s*(\d+)\s*</b>\s*</h4>", html, re.I)
    if heading:
        str_value = heading.group(1)
    else:
        match = re.search(r"STR:\s*(\d+)", html)
        if not match:
            raise RuntimeError("STR rating nebyl na stránce nalezen.")
        str_value = match.group(1)

    state = {"str": str_value}

    stabil = re.search(r"STR\(stabil\):\s*([0-9]+(?:,[0-9]+)?)", html)
    if stabil:
        state["str_stabil"] = stabil.group(1)

    minmax = re.search(r"STR\(min\)\.{3}STR\(max\):\s*(\d+)\.{2,}(\d+)", html)
    if minmax:
        state["str_min"] = minmax.group(1)
        state["str_max"] = minmax.group(2)

    return state


def format_delta(old, new):
    try:
        diff = int(new) - int(old)
    except (TypeError, ValueError):
        return ""
    if diff > 0:
        return f" (+{diff})"
    if diff < 0:
        return f" ({diff})"
    return " (beze změny čísla STR)"


def build_message(old, new):
    old_str = old.get("str", "neznámé")
    new_str = new["str"]
    lines = [
        f"🏓 Změna ELO/STR! **{old_str}** → **{new_str}**{format_delta(old.get('str'), new_str)}"
    ]

    extras = []
    if "str_stabil" in new:
        extras.append(f"STR(stabil): {new['str_stabil']}")
    if "str_min" in new and "str_max" in new:
        extras.append(f"STR(min)–STR(max): {new['str_min']}…{new['str_max']}")
    if extras:
        lines.append(" · ".join(extras))

    changed = [key for key in new if old.get(key) != new[key]]
    if changed and set(changed) != {"str"}:
        details = []
        for key in changed:
            label = {
                "str": "STR",
                "str_stabil": "STR(stabil)",
                "str_min": "STR(min)",
                "str_max": "STR(max)",
            }.get(key, key)
            details.append(f"{label}: {old.get(key, '—')} → {new[key]}")
        lines.append("Změnilo se: " + ", ".join(details))

    return "\n".join(lines)


def notify_discord(content):
    data = json.dumps({"content": content}).encode("utf-8")
    req = urllib.request.Request(
        WEBHOOK_URL,
        data=data,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "DiscordBot (https://github.com, 1.0)",
        },
    )
    urllib.request.urlopen(req, context=ssl_ctx, timeout=30)


def check_once():
    old = load_state()
    new = parse_ratings(fetch_html())
    if new == old:
        print(f"Rating se nezměnil: STR {new['str']}")
        return

    message = build_message(old, new)
    notify_discord(message)
    save_state(new)
    print(f"Discord notifikace odeslána: {old} -> {new}")


def main():
    if not LOOP:
        check_once()
        return

    print(f"Bot běží pořád, kontrola každých {POLL_SECONDS}s.")
    while True:
        try:
            check_once()
        except (urllib.error.URLError, TimeoutError, RuntimeError, OSError) as exc:
            print(f"Kontrola selhala: {exc}")
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()
