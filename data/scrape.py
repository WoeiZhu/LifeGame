# -*- coding: utf-8 -*-
"""
重生投資模擬 —— Phase 0 資料抓取腳本

抓取台灣真實市場資料，整理成遊戲用的 game_data.json。
時間軸虛構化：真實年份 (END_YEAR-50+1 ~ END_YEAR) 映射為「重生第 1~50 年」。

資料來源與降級策略：
  股市   : yfinance 抓 ^TWII 與數檔個股年線；抓不到 -> 合成走勢
  房地產 : FRED (pandas_datareader) 台灣住宅房價指數；抓不到 -> 合成走勢
  趨勢   : 由 scenario.json 手工編劇（本腳本不處理）

用法:
  pip install -r requirements.txt
  python data/scrape.py
"""
import json
import math
import os
import random
import sys

END_YEAR = 2024
GAME_YEARS = 50
START_YEAR = END_YEAR - GAME_YEARS + 1  # 1975

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_PATH = os.path.join(HERE, "game_data.json")

# 真實代號 -> 虛構化包裝。listed = 真實上市年（此前視為「尚未創立」）。
STOCKS = [
    {"id": "twii",  "ticker": "^TWII",  "fiction": "台灣大盤",   "sector": "大盤",   "listed": START_YEAR},
    {"id": "chip",  "ticker": "2330.TW", "fiction": "護國神材",   "sector": "半導體", "listed": 1994},
    {"id": "ems",   "ticker": "2317.TW", "fiction": "代工帝國",   "sector": "電子",   "listed": 1991},
    {"id": "telco", "ticker": "2412.TW", "fiction": "中央電信",   "sector": "電信",   "listed": 2000},
    {"id": "plast", "ticker": "1301.TW", "fiction": "石化龍頭",   "sector": "傳產",   "listed": 1975},
    {"id": "bank",  "ticker": "2882.TW", "fiction": "泰安金控",   "sector": "金融",   "listed": 2001},
]


def log(*a):
    print("[scrape]", *a, file=sys.stderr)


def year_of(ts):
    return ts.year


def fetch_stocks_yfinance():
    """回傳 {id: {year:int(1..50) -> close}}；失敗回傳 None。"""
    try:
        import yfinance as yf
    except Exception as e:
        log("yfinance 無法載入:", e)
        return None

    result = {}
    for s in STOCKS:
        try:
            df = yf.download(
                s["ticker"], start=f"{START_YEAR}-01-01", end=f"{END_YEAR}-12-31",
                interval="1mo", auto_adjust=True, progress=False, timeout=30,
            )
            if df is None or len(df) == 0:
                log(f"  {s['ticker']} 無資料")
                result[s["id"]] = None
                continue
            close = df["Close"]
            # 可能是多層欄位
            if hasattr(close, "columns"):
                close = close.iloc[:, 0]
            by_year = {}
            for ts, val in close.items():
                if val is None or (isinstance(val, float) and math.isnan(val)):
                    continue
                by_year[year_of(ts)] = float(val)  # 取該年最後出現值
            game = {}
            for ry, v in by_year.items():
                gy = ry - START_YEAR + 1
                if 1 <= gy <= GAME_YEARS:
                    game[gy] = round(v, 2)
            result[s["id"]] = game if game else None
            log(f"  {s['ticker']} -> {len(game)} 年")
        except Exception as e:
            log(f"  {s['ticker']} 抓取失敗:", e)
            result[s["id"]] = None
    if all(v is None for v in result.values()):
        return None
    return result


# ---------- 房地產：內政部實價登錄（高雄市買賣）----------
#
# 資料源：內政部不動產成交案件實際資訊資料供應系統
#   https://plvr.land.moi.gov.tw/DownloadSeason?season=113S1&type=zip&fileName=lvr_landcsv.zip
#   ZIP 內 e_lvr_land_a.csv = 高雄市（縣市代碼 e）買賣移轉。
# 制度自民國 101 年 8 月上路，最早季別為 101S3（2012 Q3）。
KH_CSV = "e_lvr_land_a.csv"       # 高雄市買賣
PING = 3.30579                    # 1 坪 = 3.30579 m²
CACHE_DIR = os.path.join(HERE, "_cache")

# 早年（實價登錄之前）房價名目指數（以 2012 = 100 手工編製，反映台灣房市史：
# 1987~1990 泡沫飆漲、1990~2002 盤整下修、2003 後大多頭）。用於把 2012 真實
# 中位單價往前回推 1975~2011。
EARLY_INDEX = {
    1975: 8, 1976: 9, 1977: 11, 1978: 14, 1979: 17, 1980: 20, 1981: 22, 1982: 22,
    1983: 23, 1984: 24, 1985: 24, 1986: 26, 1987: 32, 1988: 45, 1989: 62, 1990: 70,
    1991: 68, 1992: 70, 1993: 71, 1994: 73, 1995: 72, 1996: 71, 1997: 72, 1998: 71,
    1999: 69, 2000: 67, 2001: 63, 2002: 61, 2003: 62, 2004: 68, 2005: 73, 2006: 77,
    2007: 82, 2008: 83, 2009: 85, 2010: 92, 2011: 97, 2012: 100,
}


def _seasons(start_real=2012, start_season=3, end_real=END_YEAR):
    """產生實價登錄季別代碼，如 '101S3'。"""
    for ry in range(start_real, end_real + 1):
        for s in range(1, 5):
            if ry == start_real and s < start_season:
                continue
            yield ry, f"{ry - 1911}S{s}"


def _download_season(code):
    """下載某季 ZIP（含快取），回傳本地路徑或 None。"""
    import urllib.request
    os.makedirs(CACHE_DIR, exist_ok=True)
    path = os.path.join(CACHE_DIR, f"{code}.zip")
    if os.path.exists(path) and os.path.getsize(path) > 1000:
        return path
    url = f"https://plvr.land.moi.gov.tw/DownloadSeason?season={code}&type=zip&fileName=lvr_landcsv.zip"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=60) as r:
            blob = r.read()
        if len(blob) < 1000:
            return None
        with open(path, "wb") as f:
            f.write(blob)
        return path
    except Exception as e:
        log(f"  下載 {code} 失敗:", e)
        return None


def fetch_realestate_lvr():
    """抓高雄市實價登錄，回傳 {real_year: 中位每坪單價(元)} 或 None。"""
    import csv
    import io
    import zipfile
    import statistics

    by_year = {}  # real_year -> [單價元/m², ...]
    got = 0
    for ry, code in _seasons():
        path = _download_season(code)
        if not path:
            continue
        try:
            with zipfile.ZipFile(path) as z:
                if KH_CSV not in z.namelist():
                    continue
                raw = z.read(KH_CSV).decode("utf-8-sig")
        except Exception as e:
            log(f"  解析 {code} 失敗:", e)
            continue
        got += 1
        for row in list(csv.reader(io.StringIO(raw)))[2:]:  # 略過中英文表頭
            try:
                d = row[7].strip()               # 交易年月日（民國）
                sign = row[1]                    # 交易標的
                unit = float(row[22])            # 單價元平方公尺
            except (IndexError, ValueError):
                continue
            if len(d) < 6 or unit <= 0:
                continue
            if "房地" not in sign and "建物" not in sign:  # 排除純土地/車位
                continue
            tyear = int(d[:-4]) + 1911
            if START_YEAR <= tyear <= END_YEAR:
                by_year.setdefault(tyear, []).append(unit)

    if got == 0 or not by_year:
        return None

    out = {}
    for ry, vals in by_year.items():
        if len(vals) < 1000:        # 樣本太少（2010~2011 多為零星晚登錄個案），略過
            continue
        out[ry] = round(statistics.median(vals) * PING)  # 中位每坪單價（元）
    log(f"房價（高雄實價登錄）成功季別 {got}，有效年份 {sorted(out)}")
    return out or None


def build_realestate():
    """回傳 [{year(1..50), price(元/坪), index, source}]，早年以指數合成。"""
    real = fetch_realestate_lvr()
    if real:
        anchor_year = min(real)                 # 最早有效真實年
        anchor_price = real[anchor_year]
        anchor_idx = EARLY_INDEX.get(anchor_year, 100)
        log(f"真實錨點 {anchor_year} 中位每坪 {anchor_price:,} 元")
    else:
        log("實價登錄抓取失敗，全程改用合成房價")
        anchor_year, anchor_price, anchor_idx = 2012, 250000, 100

    out = []
    for ry in range(START_YEAR, END_YEAR + 1):
        gy = ry - START_YEAR + 1
        if real and ry in real:
            price, src = real[ry], "lvr"
        else:
            idx = EARLY_INDEX.get(ry, anchor_idx)
            price, src = round(anchor_price * idx / anchor_idx), "synth"
        out.append({"year": gy, "price": price, "source": src})
    return out


# ---------- 合成資料備援（真實抓不到時，產生內部一致的假走勢）----------

def synth_series(seed, start_val, years, drift, vol, listed_game_year=1):
    rnd = random.Random(seed)
    out = {}
    v = start_val
    for gy in range(1, years + 1):
        step = drift + rnd.uniform(-vol, vol)
        v = max(1.0, v * (1 + step))
        if gy >= listed_game_year:
            out[gy] = round(v, 2)
    return out


def synth_stocks():
    log("使用合成股市資料 (fallback)")
    out = {}
    for i, s in enumerate(STOCKS):
        lg = max(1, s["listed"] - START_YEAR + 1)
        drift = 0.09 if s["sector"] in ("半導體", "電子") else 0.05
        vol = 0.28 if s["sector"] in ("半導體", "電子") else 0.18
        out[s["id"]] = synth_series(1000 + i, 20 + i * 5, GAME_YEARS, drift, vol, lg)
    return out


def synth_realestate():
    log("使用合成房價資料 (fallback)")
    return synth_series(777, 100.0, GAME_YEARS, 0.05, 0.06, 1)


def load_existing_stocks():
    """沿用現有 game_data.json 的股市資料（股市已定案，不重抓）。"""
    if not os.path.exists(OUT_PATH):
        return None
    try:
        with open(OUT_PATH, encoding="utf-8") as f:
            return json.load(f).get("stocks")
    except Exception as e:
        log("讀取既有 game_data.json 失敗:", e)
        return None


def build_stocks_fresh():
    stocks_data = fetch_stocks_yfinance() or {}
    if not stocks_data or all(v is None for v in stocks_data.values()):
        stocks_data = synth_stocks()
    synth_backup = None
    for s in STOCKS:
        if stocks_data.get(s["id"]) is None:
            if synth_backup is None:
                synth_backup = synth_stocks()
            stocks_data[s["id"]] = synth_backup[s["id"]]
    stocks_out = []
    for s in STOCKS:
        series = stocks_data[s["id"]]
        prices = [{"year": gy, "close": series[gy]} for gy in sorted(series)]
        stocks_out.append({
            "id": s["id"], "fictionName": s["fiction"], "sector": s["sector"],
            "realTicker": s["ticker"], "listedGameYear": max(1, s["listed"] - START_YEAR + 1),
            "prices": prices,
        })
    return stocks_out


def build():
    # 股市已定案：優先沿用現有資料，沒有才重抓
    stocks_out = load_existing_stocks()
    if stocks_out:
        log(f"沿用既有股市資料 {len(stocks_out)} 檔")
    else:
        stocks_out = build_stocks_fresh()

    re_out = build_realestate()

    game = {
        "meta": {
            "startRealYear": START_YEAR, "endRealYear": END_YEAR, "gameYears": GAME_YEARS,
            "note": "年份已虛構化；股市名稱為改名包裝。房價為高雄市實價登錄中位每坪單價，"
                    "2012 前以房價指數回推合成。",
        },
        "stocks": stocks_out,
        "realEstate": re_out,
    }
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(game, f, ensure_ascii=False, indent=2)
    js_path = os.path.join(HERE, "game_data.js")
    with open(js_path, "w", encoding="utf-8") as f:
        f.write("window.GAME_DATA = " + json.dumps(game, ensure_ascii=False) + ";")
    log(f"已輸出 {OUT_PATH} 與 {js_path}")
    log(f"股票 {len(stocks_out)} 檔、房價 {len(re_out)} 年")


if __name__ == "__main__":
    build()
