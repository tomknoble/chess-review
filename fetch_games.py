"""Download your latest games straight from Chess.com's free public data service.

Runs automatically inside the GitHub workflow. Games are written to games/zz_auto_YYYY-MM.pgn
in the temporary build folder only; nothing in your repo changes. If the download fails for any
reason the script just prints a note and the build carries on with the games already in the repo.
"""
import json, os, sys, urllib.request, datetime, io
import chess.pgn

HERE = os.path.dirname(os.path.abspath(__file__))
API = os.environ.get("CHESS_API", "https://api.chess.com")
UA = {"User-Agent": "chess-review (github pages project; contact: via GitHub)"}


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def normalise(game, offset_min):
    """Rewrite headers to the same style as a Chess.com manual export so de-duplication works."""
    h = game.headers
    end_date = h.get("EndDate") or h.get("UTCDate") or h.get("Date", "1970.01.01")
    end_time = (h.get("EndTime") or h.get("UTCTime") or "00:00:00").split(" ")[0]
    try:
        utc = datetime.datetime.strptime(end_date + " " + end_time, "%Y.%m.%d %H:%M:%S")
        local = utc + datetime.timedelta(minutes=offset_min)
        date = local.strftime("%Y.%m.%d")
    except ValueError:
        date = h.get("Date", end_date)
    new = chess.pgn.Game()
    for k, v in [("Event", h.get("Event", "Live Chess")), ("Site", "Chess.com"), ("Date", date), ("Round", "-"),
                 ("White", h.get("White", "?")), ("Black", h.get("Black", "?")), ("Result", h.get("Result", "*")),
                 ("WhiteElo", h.get("WhiteElo", "")), ("BlackElo", h.get("BlackElo", "")),
                 ("TimeControl", h.get("TimeControl", "")), ("EndTime", end_time + " GMT+0000"),
                 ("Termination", h.get("Termination", ""))]:
        new.headers[k] = v
    new.add_line(list(game.mainline_moves()))
    return new


def main():
    cfg = json.load(open(os.path.join(HERE, "config.json")))
    user = cfg["username"].lower()
    months = int(cfg.get("fetch_months", 3))
    offset = int(cfg.get("utc_offset_minutes", 330))
    out_dir = os.path.join(HERE, "games")
    os.makedirs(out_dir, exist_ok=True)
    try:
        archives = json.loads(get(f"{API}/pub/player/{user}/games/archives")).get("archives", [])
    except Exception as e:  # network blocked, username wrong, service down ...
        print(f"Could not reach Chess.com ({e}). Continuing with the games already in the repo.")
        return
    total = 0
    for url in archives[-months:]:
        ym = "-".join(url.rstrip("/").split("/")[-2:])
        try:
            pgn = get(url.replace("https://api.chess.com", API) + "/pgn")
        except Exception as e:
            print(f"  {ym}: failed ({e})")
            continue
        games, f = [], io.StringIO(pgn)
        while True:
            try:
                g = chess.pgn.read_game(f)
            except Exception:
                break
            if g is None:
                break
            games.append(normalise(g, offset))
        if games:
            with open(os.path.join(out_dir, f"zz_auto_{ym}.pgn"), "w", encoding="utf-8") as o:
                for g in games:
                    print(g, file=o, end="\n\n")
        total += len(games)
        print(f"  {ym}: {len(games)} games")
    print(f"Fetched {total} games from Chess.com.")


if __name__ == "__main__":
    main()
