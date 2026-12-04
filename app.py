import io
import re
import time
import html
import calendar
from concurrent.futures import ThreadPoolExecutor
import requests
import pandas as pd
import streamlit as st
import yfinance as yf
import feedparser
from streamlit_autorefresh import st_autorefresh

st.set_page_config(page_title="Piyasa Paneli", page_icon="📈", layout="wide")
st_autorefresh(interval=5 * 60 * 1000, key="yenile")  # 5 dk'da bir yenilenir

YESIL, KIRMIZI = "#168A4A", "#C8102E"
OZ_GRAM = 31.1035

# ---------- GÖRÜNÜM ----------
st.markdown("""<style>
.stApp {background:#F3F4F6;}
header[data-testid="stHeader"] {background:transparent;}
.block-container {padding-top:0.6rem; padding-bottom:3rem; max-width:1100px;}
.ust {background:#37475A; color:#fff; padding:14px 18px; border-radius:12px 12px 0 0; display:flex; justify-content:space-between; align-items:center;}
.ust b {font-size:1.3rem; letter-spacing:.3px;}
.ust span {font-size:.75rem; opacity:.8;}
.serit {display:grid; grid-template-columns:repeat(4,1fr); background:#fff; border:1px solid #E5E7EB; border-radius:0 0 12px 12px; margin-bottom:14px;}
.serit div {padding:10px; border-right:1px solid #E5E7EB;}
.serit div:last-child {border-right:none;}
.serit small {display:block; color:#6B7280; font-size:.66rem; font-weight:600; text-transform:uppercase;}
.serit strong {font-size:1rem; display:block;}
.serit em {font-style:normal; font-size:.76rem;}
div[data-baseweb="tab-list"] {background:#fff; border:1px solid #E5E7EB; border-radius:999px; padding:4px; gap:2px; overflow-x:auto;}
button[data-baseweb="tab"] {border-radius:999px; font-weight:600; padding:6px 14px; height:auto;}
button[data-baseweb="tab"][aria-selected="true"] {background:#E5E7EB; color:#111;}
div[data-baseweb="tab-highlight"], div[data-baseweb="tab-border"] {display:none;}
.bolum {font-family:Georgia,'Times New Roman',serif; font-weight:700; font-size:1.45rem; margin:22px 0 8px; padding-top:14px; border-top:1px solid #111; background:linear-gradient(#111,#111) top left/65% 6px no-repeat;}
.buyuk {font-size:2.3rem; font-weight:800; text-align:center; margin:8px 0 2px;}
.buyuk small {font-size:1.2rem; font-weight:600;}
.tbl {width:100%; border-collapse:collapse; background:#fff; border:1px solid #E5E7EB; font-size:.95rem;}
.tbl th {text-align:right; font-size:.7rem; color:#6B7280; padding:10px 12px; border-bottom:1px solid #E5E7EB;}
.tbl td {text-align:right; padding:11px 12px; border-bottom:1px solid #EEF0F3;}
.tbl th:first-child, .tbl td:first-child {text-align:left; font-weight:600;}
div[data-testid="stMetric"] {background:#fff; border:1px solid #E5E7EB; border-radius:12px; padding:12px 14px;}
.hg {display:grid; grid-template-columns:repeat(auto-fill,minmax(250px,1fr)); gap:14px; margin-bottom:10px;}
.hk {background:#fff; border:1px solid #E5E7EB; border-radius:12px; overflow:hidden; display:flex; flex-direction:column;}
.hk img, .hk .yok {width:100%; height:160px; object-fit:cover; background:#E5E7EB; display:block;}
.hk .yok {display:flex; align-items:center; justify-content:center; font-size:2rem; color:#9CA3AF;}
.hk .ic {padding:10px 12px 14px;}
.hk .kay {font-size:.7rem; font-weight:700; color:#C8102E; text-transform:uppercase;}
.hk .kay span {color:#6B7280; font-weight:500; text-transform:none;}
.hk a.bs {color:#111; text-decoration:none; font-weight:700; line-height:1.3; display:block; margin-top:4px;}
</style>""", unsafe_allow_html=True)

# ---------- AYARLAR ----------
COINLER = {
    "bitcoin": "BTC", "ethereum": "ETH", "solana": "SOL", "binancecoin": "BNB",
    "ripple": "XRP", "cardano": "ADA", "dogecoin": "DOGE", "avalanche-2": "AVAX",
    "chainlink": "LINK", "the-open-network": "TON", "polkadot": "DOT", "litecoin": "LTC",
}
DOVIZ = {"Dolar/TL": "USDTRY=X", "Euro/TL": "EURTRY=X", "Sterlin/TL": "GBPTRY=X",
         "İsviçre Frangı/TL": "CHFTRY=X", "100 Yen/TL": "JPYTRY=X"}
PARITE = {"EUR/USD": "EURUSD=X", "USD/JPY": "USDJPY=X", "GBP/USD": "GBPUSD=X",
          "EUR/JPY": "EURJPY=X", "USD/CHF": "USDCHF=X"}
TR_ENDEKS = {"BIST 100": "XU100.IS", "BIST 30": "XU030.IS",
             "BIST Banka": "XBANK.IS", "BIST Sınai": "XUSIN.IS"}
DUNYA = {"Dow Jones": "^DJI", "S&P 500": "^GSPC", "Nasdaq": "^IXIC", "DAX": "^GDAXI",
         "FTSE 100": "^FTSE", "CAC 40": "^FCHI", "Nikkei": "^N225",
         "Hang Seng": "^HSI", "Shanghai": "000001.SS", "KOSPI": "^KS11"}
EMTIA = {"Ons altın ($)": "GC=F", "Ons gümüş ($)": "SI=F", "Platin ($)": "PL=F",
         "Paladyum ($)": "PA=F", "Brent petrol ($)": "BZ=F", "WTI petrol ($)": "CL=F",
         "Bakır ($)": "HG=F", "Doğalgaz ($)": "NG=F"}
TARIM = {"Kahve": "KC=F", "Kakao": "CC=F", "Pamuk": "CT=F"}
DIGER = {"VIX": "^VIX", "Dolar endeksi": "DX-Y.NYB", "ABD 10 yıllık tahvil (%)": "^TNX"}
HISSELER = ["AKBNK.IS", "ARCLK.IS", "ASELS.IS", "BIMAS.IS", "EKGYO.IS", "EREGL.IS",
            "FROTO.IS", "GARAN.IS", "HEKTS.IS", "ISCTR.IS", "KCHOL.IS", "KRDMD.IS",
            "MGROS.IS", "PETKM.IS", "PGSUS.IS", "SAHOL.IS", "SASA.IS", "SISE.IS",
            "TCELL.IS", "THYAO.IS", "TOASO.IS", "TUPRS.IS", "YKBNK.IS"]
# Haber kaynakları (RSS). Çalışmayan kaynak atlanır; istediğini ekleyip çıkarabilirsin.
HABER_KAYNAKLARI = {
    "Ekonomi": {
        "Bloomberg HT": "https://www.bloomberght.com/rss",
        "Habertürk": "https://www.haberturk.com/rss/ekonomi.xml",
        "NTV": "https://www.ntv.com.tr/ekonomi.rss",
        "CNN Türk": "https://www.cnnturk.com/feed/rss/ekonomi/news",
    },
    "Kripto": {
        "Cointelegraph TR": "https://tr.cointelegraph.com/rss",
        "CoinDesk": "https://www.coindesk.com/arc/outboundfeeds/rss/",
    },
}
HABER_YEDEK = {"Ekonomi": "borsa OR dolar OR altın OR faiz", "Kripto": "bitcoin OR kripto"}
UA = {"User-Agent": "Mozilla/5.0 (compatible; PiyasaPaneli/1.0)"}
TCMB_SERILER = {
    "TP.TRY.MT01": "1 aya kadar", "TP.TRY.MT02": "3 aya kadar", "TP.TRY.MT03": "6 aya kadar",
    "TP.TRY.MT04": "1 yıla kadar", "TP.TRY.MT05": "1 yıl ve üzeri", "TP.TRY.MT06": "Toplam",
}
PERIYOTLAR = {"1 ay": "1mo", "3 ay": "3mo", "6 ay": "6mo", "1 yıl": "1y"}

# ---------- YARDIMCILAR ----------
def tr(x, n=2):
    s = f"{x:,.{n}f}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".")

def renk_ok(p):
    return (YESIL, "▲") if p >= 0 else (KIRMIZI, "▼")

def tablo(baslik, satirlar, sutun="SON"):
    satirlar = [s for s in satirlar if s]
    if not satirlar:
        return
    h = f'<div class="bolum">{baslik}</div><table class="tbl"><tr><th></th><th>{sutun}</th><th>%</th></tr>'
    for ad, d, p in satirlar:
        c, ok = renk_ok(p)
        h += f'<tr><td>{ad}</td><td>{d}</td><td style="color:{c}">{ok} {abs(p):.2f}</td></tr>'
    st.markdown(h + "</table>", unsafe_allow_html=True)

def buyuk(deger, p):
    c, ok = renk_ok(p)
    st.markdown(f'<div class="buyuk"><span style="color:{c}">{deger}</span> '
                f'<small>{ok} {abs(p):.2f}%</small></div>', unsafe_allow_html=True)

def _fiyat(s):
    try:
        h = yf.Ticker(s).history(period="5d")["Close"].dropna()
        return float(h.iloc[-1]), float(h.iloc[-1] / h.iloc[-2] * 100 - 100)
    except Exception:
        return None

@st.cache_data(ttl=300)
def toplu(semboller):
    with ThreadPoolExecutor(max_workers=10) as ex:
        sonuc = list(ex.map(_fiyat, semboller))
    return {s: r for s, r in zip(semboller, sonuc) if r}

@st.cache_data(ttl=900)
def gecmis(sembol, periyot):
    h = yf.Ticker(sembol).history(period=periyot)["Close"].dropna().copy()
    h.index = h.index.tz_localize(None)
    return h.rename("Fiyat").to_frame()

@st.cache_data(ttl=900)
def gram_gecmis(sembol, periyot):
    ons = yf.Ticker(sembol).history(period=periyot)["Close"].copy()
    kur = yf.Ticker("USDTRY=X").history(period=periyot)["Close"].copy()
    ons.index = ons.index.tz_localize(None).normalize()
    kur.index = kur.index.tz_localize(None).normalize()
    ons = ons[~ons.index.duplicated(keep="last")]
    kur = kur[~kur.index.duplicated(keep="last")]
    df = pd.concat([ons.rename("ons"), kur.rename("kur")], axis=1).sort_index().ffill().dropna()
    return (df["ons"] * df["kur"] / OZ_GRAM).rename("Gram (₺)").to_frame()

@st.cache_data(ttl=120)
def kripto():
    r = requests.get("https://api.coingecko.com/api/v3/coins/markets",
                     params={"vs_currency": "usd", "ids": ",".join(COINLER),
                             "price_change_percentage": "24h"}, timeout=15)
    r.raise_for_status()
    df = pd.DataFrame(r.json())
    df["Sembol"] = df["id"].map(COINLER)
    return df[["Sembol", "current_price", "price_change_percentage_24h"]]

@st.cache_data(ttl=600)
def kripto_gecmis(coin_id, gun):
    r = requests.get(f"https://api.coingecko.com/api/v3/coins/{coin_id}/market_chart",
                     params={"vs_currency": "usd", "days": gun}, timeout=15)
    r.raise_for_status()
    p = pd.DataFrame(r.json()["prices"], columns=["t", "Fiyat ($)"])
    p["Tarih"] = pd.to_datetime(p["t"], unit="ms")
    return p.set_index("Tarih")[["Fiyat ($)"]]

# ---------- HABER ----------
def resim_bul(e):
    for anahtar in ("media_thumbnail", "media_content"):
        for m in e.get(anahtar, []) or []:
            if m.get("url"):
                return m["url"]
    for l in e.get("links", []) or []:
        if l.get("rel") == "enclosure" and "image" in (l.get("type") or ""):
            return l.get("href")
    for en in e.get("enclosures", []) or []:
        if "image" in (en.get("type") or ""):
            return en.get("href")
    metin = (e.get("summary", "") or "") + " ".join(
        c.get("value", "") for c in (e.get("content", []) or []))
    m = re.search(r'<img[^>]+src=["\']([^"\']+)', metin)
    return m.group(1) if m else None

def og_resim(link):
    try:
        r = requests.get(link, headers=UA, timeout=6)
        m = (re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', r.text)
             or re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']', r.text))
        return m.group(1) if m else None
    except Exception:
        return None

@st.cache_data(ttl=900)
def haber_listesi(kaynaklar, adet):
    kayitlar, gorulen = [], set()
    for ad, url in kaynaklar:
        try:
            r = requests.get(url, headers=UA, timeout=10)
            r.raise_for_status()
            f = feedparser.parse(r.content)
        except Exception:
            continue
        for e in f.entries[:8]:
            baslik = (e.get("title") or "").strip()
            if not baslik or baslik in gorulen:
                continue
            gorulen.add(baslik)
            ts = calendar.timegm(e.published_parsed) if e.get("published_parsed") else 0
            kayitlar.append({"kaynak": ad, "baslik": baslik, "link": e.get("link", ""),
                             "ts": ts, "resim": resim_bul(e)})
    kayitlar.sort(key=lambda x: x["ts"], reverse=True)
    kayitlar = kayitlar[:adet]
    eksik = [k for k in kayitlar if not k["resim"] and k["link"]]
    if eksik:
        with ThreadPoolExecutor(max_workers=6) as ex:
            for k, r in zip(eksik, ex.map(lambda k: og_resim(k["link"]), eksik)):
                k["resim"] = r
    return kayitlar

@st.cache_data(ttl=1800)
def haber_yedek(sorgu):
    url = ("https://news.google.com/rss/search?q=" + requests.utils.quote(sorgu)
           + "+when:1d&hl=tr&gl=TR&ceid=TR:tr")
    return feedparser.parse(url).entries[:10]

def once(ts):
    if not ts:
        return ""
    d = int(time.time() - ts)
    if d < 3600:
        return f"{max(d // 60, 1)} dk önce"
    if d < 86400:
        return f"{d // 3600} sa önce"
    return f"{d // 86400} gün önce"

def haber_kartlari(kategori, adet):
    kaynaklar = tuple(HABER_KAYNAKLARI[kategori].items())
    try:
        liste = haber_listesi(kaynaklar, adet)
    except Exception:
        liste = []
    if not liste:
        try:
            for e in haber_yedek(HABER_YEDEK[kategori])[:adet]:
                st.markdown(f"- [{e.title}]({e.link})")
        except Exception:
            st.info("Haberler şu an alınamadı.")
        return
    h = '<div class="hg">'
    for x in liste:
        link = html.escape(x["link"], quote=True)
        if x["resim"]:
            img = (f'<img src="{html.escape(x["resim"], quote=True)}" '
                   f'referrerpolicy="no-referrer" loading="lazy" alt="">')
        else:
            img = '<div class="yok">📰</div>'
        h += (f'<div class="hk"><a href="{link}" target="_blank" rel="noopener">{img}</a>'
              f'<div class="ic"><div class="kay">{html.escape(x["kaynak"])} '
              f'<span>· {once(x["ts"])}</span></div>'
              f'<a class="bs" href="{link}" target="_blank" rel="noopener">{html.escape(x["baslik"])}</a>'
              f'</div></div>')
    st.markdown(h + "</div>", unsafe_allow_html=True)

# ---------- FAİZ VERİSİ ----------
@st.cache_data(ttl=6 * 3600)
def fed_faizi():
    r = requests.get("https://fred.stlouisfed.org/graph/fredgraph.csv?id=FEDFUNDS", timeout=15)
    r.raise_for_status()
    return pd.read_csv(io.StringIO(r.text)).tail(24)

@st.cache_data(ttl=6 * 3600)
def tcmb_faiz(anahtar):
    seri = "-".join(TCMB_SERILER)
    bas = (pd.Timestamp.today() - pd.Timedelta(days=365)).strftime("%d-%m-%Y")
    bit = pd.Timestamp.today().strftime("%d-%m-%Y")
    adresler = [
        f"https://evds3.tcmb.gov.tr/igmevdsms-dis/series={seri}&startDate={bas}&endDate={bit}&type=json",
        f"https://evds2.tcmb.gov.tr/service/evds/series={seri}&startDate={bas}&endDate={bit}&type=json",
    ]
    son_hata, df = None, None
    for url in adresler:
        try:
            r = requests.get(url, headers={"key": anahtar}, timeout=20)
            r.raise_for_status()
            df = pd.DataFrame(r.json()["items"])
            break
        except Exception as e:
            son_hata = e
    if df is None:
        raise son_hata
    df = df.drop(columns=["UNIXTIME"], errors="ignore")
    df = df.rename(columns={k.replace(".", "_"): v for k, v in TCMB_SERILER.items()})
    df["Tarih"] = pd.to_datetime(df["Tarih"], format="%d-%m-%Y", errors="coerce")
    for c in df.columns:
        if c != "Tarih":
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df.sort_values("Tarih")

# ---------- VERİ ----------
TUM = set(DOVIZ.values()) | set(PARITE.values()) | set(TR_ENDEKS.values()) | set(DUNYA.values())
TUM |= set(EMTIA.values()) | set(TARIM.values()) | set(DIGER.values()) | set(HISSELER)
V = toplu(tuple(sorted(TUM)))

def satirlar(sozluk, n=2):
    out = []
    for ad, kod in sozluk.items():
        r = V.get(kod)
        if r:
            c = 100 if kod == "JPYTRY=X" else 1
            out.append((ad, tr(r[0] * c, n), r[1]))
    return out

gram = {}
if "USDTRY=X" in V:
    kur, kur_p = V["USDTRY=X"]
    for ad, kod in [("Gram altın (₺)", "GC=F"), ("Gram gümüş (₺)", "SI=F")]:
        if kod in V:
            ons, ons_p = V[kod]
            gram[ad] = (ons * kur / OZ_GRAM, ((1 + ons_p / 100) * (1 + kur_p / 100) - 1) * 100)

# ---------- ÜST ŞERİT ----------
simdi = pd.Timestamp.now(tz="Europe/Istanbul").strftime("%d.%m.%Y %H:%M")
oge = []
if "XU100.IS" in V: oge.append(("BIST 100", tr(V["XU100.IS"][0]), V["XU100.IS"][1]))
if "USDTRY=X" in V: oge.append(("Dolar/TL", tr(V["USDTRY=X"][0], 3), V["USDTRY=X"][1]))
if "Gram altın (₺)" in gram: oge.append(("Gram altın", tr(gram["Gram altın (₺)"][0], 0), gram["Gram altın (₺)"][1]))
if "BZ=F" in V: oge.append(("Brent", tr(V["BZ=F"][0]), V["BZ=F"][1]))
h = f'<div class="ust"><b>📈 Piyasa Paneli</b><span>{simdi}</span></div><div class="serit">'
for ad, d, p in oge:
    c, ok = renk_ok(p)
    h += f'<div><small>{ad}</small><strong style="color:{c}">{d}</strong><em style="color:{c}">{ok} {abs(p):.2f}</em></div>'
st.markdown(h + "</div>", unsafe_allow_html=True)
if not V:
    st.error("Piyasa verisi alınamadı. Birkaç dakika sonra tekrar dene.")

sek = st.tabs(["Özet", "Borsa", "Döviz", "Emtia", "Kripto", "Faiz", "Haber"])

# --- Özet
with sek[0]:
    tablo("Borsa", satirlar({"BIST 100": "XU100.IS", "Dow Jones": "^DJI", "S&P 500": "^GSPC",
                             "Nasdaq": "^IXIC", "DAX": "^GDAXI"}))
    tablo("Döviz", satirlar({"Dolar/TL": "USDTRY=X", "Euro/TL": "EURTRY=X", "Sterlin/TL": "GBPTRY=X"}, 3))
    tablo("Altın ve emtia", [(a, tr(d, 2), p) for a, (d, p) in gram.items()]
          + satirlar({"Ons altın ($)": "GC=F", "Brent petrol ($)": "BZ=F"}))
    try:
        k = kripto()
        tablo("Kripto", [(r.Sembol, "$" + tr(r.current_price, 2), r.price_change_percentage_24h or 0.0)
                         for r in k[k.Sembol.isin(["BTC", "ETH", "SOL"])].itertuples()], "FİYAT")
    except Exception as e:
        st.warning(f"Kripto alınamadı: {e}")
    st.markdown('<div class="bolum">Son haberler</div>', unsafe_allow_html=True)
    haber_kartlari("Ekonomi", 4)

# --- Borsa
with sek[1]:
    if "XU100.IS" in V:
        buyuk(tr(V["XU100.IS"][0]), V["XU100.IS"][1])
    per = st.radio("Süre", list(PERIYOTLAR), index=1, horizontal=True, key="borsa_per")
    try:
        st.area_chart(gecmis("XU100.IS", PERIYOTLAR[per]), color=KIRMIZI)
    except Exception as e:
        st.warning(f"Grafik alınamadı: {e}")
    tablo("BIST", satirlar(TR_ENDEKS))
    hs = [(k.replace(".IS", ""), tr(V[k][0]), V[k][1]) for k in HISSELER if k in V]
    hs.sort(key=lambda x: x[2], reverse=True)
    tablo("En çok artanlar (seçili büyük hisseler)", hs[:5])
    tablo("En çok azalanlar (seçili büyük hisseler)", hs[::-1][:5])
    tablo("Dünya borsaları", satirlar(DUNYA))
    st.markdown('<div class="bolum">Takip listem</div>', unsafe_allow_html=True)
    kodlar = st.text_input("Hisse kodları (virgülle, sonuna .IS ekle)", "THYAO.IS, ASELS.IS, GARAN.IS")
    liste = tuple(x.strip().upper() for x in kodlar.split(",") if x.strip())
    vv = toplu(liste) if liste else {}
    tablo("Takip listem", [(k.replace(".IS", ""), tr(vv[k][0]), vv[k][1]) for k in liste if k in vv])
    st.caption("Veriler Yahoo Finance kaynaklı, yaklaşık 15 dk gecikmelidir.")

# --- Döviz
with sek[2]:
    if "USDTRY=X" in V:
        buyuk(tr(V["USDTRY=X"][0], 3), V["USDTRY=X"][1])
    dsec = st.selectbox("Kur grafiği", list(DOVIZ), index=0)
    dper = st.radio("Süre", list(PERIYOTLAR), index=1, horizontal=True, key="doviz_per")
    try:
        st.area_chart(gecmis(DOVIZ[dsec], PERIYOTLAR[dper]), color=KIRMIZI)
    except Exception as e:
        st.warning(f"Grafik alınamadı: {e}")
    tablo("Döviz", satirlar(DOVIZ, 3))
    tablo("Pariteler", satirlar(PARITE, 4))

# --- Emtia
with sek[3]:
    if "Gram altın (₺)" in gram:
        buyuk(tr(gram["Gram altın (₺)"][0], 2) + " ₺", gram["Gram altın (₺)"][1])
    metal = st.radio("Metal", ["Altın", "Gümüş"], horizontal=True, key="metal")
    mper = st.radio("Süre", list(PERIYOTLAR), index=1, horizontal=True, key="metal_per")
    try:
        st.area_chart(gram_gecmis("GC=F" if metal == "Altın" else "SI=F", PERIYOTLAR[mper]), color=KIRMIZI)
    except Exception as e:
        st.warning(f"Grafik alınamadı: {e}")
    tablo("Gram fiyatlar (₺)", [(a, tr(d, 2), p) for a, (d, p) in gram.items()])
    st.caption("Gram fiyat = ons × USD/TRY ÷ 31,1035. Kuyumcu/serbest piyasa fiyatından farklı olabilir.")
    tablo("Emtia", satirlar(EMTIA))
    tablo("Tarım", satirlar(TARIM))
    tablo("Diğer göstergeler", satirlar(DIGER))

# --- Kripto
with sek[4]:
    try:
        k = kripto()
        tablo("Kripto", [(r.Sembol, "$" + tr(r.current_price, 4 if r.current_price < 10 else 2),
                          r.price_change_percentage_24h or 0.0) for r in k.itertuples()], "FİYAT (24s)")
    except Exception as e:
        st.error(f"Kripto verisi alınamadı: {e}")
    secim = st.selectbox("Coin", list(COINLER.values()), index=0)
    gun = st.radio("Süre", [7, 30, 90, 365], index=1, horizontal=True,
                   format_func=lambda x: f"{x} gün", key="kripto_gun")
    try:
        st.area_chart(kripto_gecmis({v: k for k, v in COINLER.items()}[secim], gun), color=KIRMIZI)
    except Exception as e:
        st.warning(f"Grafik alınamadı (CoinGecko limiti olabilir, biraz sonra dene): {e}")

# --- Faiz
with sek[5]:
    st.markdown('<div class="bolum">ABD</div>', unsafe_allow_html=True)
    try:
        ff = fed_faizi()
        st.metric("Fed fonlama faizi (%)", f"{ff.iloc[-1, 1]:.2f}")
        st.line_chart(ff.set_index(ff.columns[0]), color=KIRMIZI)
    except Exception as e:
        st.warning(f"Fed verisi alınamadı: {e}")
    if "^TNX" in V:
        st.metric("ABD 10 yıllık tahvil (%)", f"{V['^TNX'][0]:.2f}")

    st.markdown('<div class="bolum">Türkiye</div>', unsafe_allow_html=True)
    pf = st.secrets.get("POLITIKA_FAIZI", "")
    if pf:
        st.metric("TCMB politika faizi (%)", pf)
        st.caption("Son karar tarihi: " + str(st.secrets.get("POLITIKA_TARIHI", "-")))
    anahtar = st.secrets.get("EVDS_KEY", "")
    if anahtar:
        try:
            t = tcmb_faiz(anahtar)
            sut = [c for c in t.columns if c != "Tarih"]
            son = t.dropna(how="all", subset=sut).iloc[-1]
            st.caption(f"TL mevduat faizleri (akım, %), son veri: {son['Tarih']:%d.%m.%Y}")
            tablo("TL mevduat faizi", [(ad, tr(son[ad]), 0.0) for ad in sut], "%")
            st.line_chart(t.set_index("Tarih")[["3 aya kadar", "Toplam"]], color=[KIRMIZI, "#37475A"])
        except Exception as e:
            st.warning(f"TCMB verisi alınamadı: {e}")
    else:
        st.info("EVDS API anahtarı eklenmemiş (Secrets'a EVDS_KEY yaz).")

# --- Haber
with sek[6]:
    for kategori in HABER_KAYNAKLARI:
        st.markdown(f'<div class="bolum">{kategori}</div>', unsafe_allow_html=True)
        haber_kartlari(kategori, 12)
