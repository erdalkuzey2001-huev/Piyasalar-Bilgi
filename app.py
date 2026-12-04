import io
import requests
import pandas as pd
import streamlit as st
import yfinance as yf
import feedparser
from streamlit_autorefresh import st_autorefresh

st.set_page_config(page_title="Piyasa Paneli", page_icon="📈", layout="wide")
st_autorefresh(interval=5 * 60 * 1000, key="yenile")  # 5 dk'da bir sayfa yenilenir

# ---------- GÖRÜNÜM ----------
st.markdown("""
<style>
.block-container {padding-top: 1.2rem; padding-bottom: 3rem; max-width: 1200px;}
div[data-testid="stMetric"] {
    background: linear-gradient(145deg, #151B27, #1B2333);
    border: 1px solid #263044; border-radius: 16px;
    padding: 14px 16px; box-shadow: 0 2px 10px rgba(0,0,0,.25);
}
div[data-testid="stMetricLabel"] p {color: #9AA4B5; font-size: .85rem;}
div[data-testid="stMetricValue"] {font-weight: 700;}
button[data-baseweb="tab"] {font-weight: 600;}
h2, h3 {letter-spacing: .2px;}
.baslik {
    font-size: 1.9rem; font-weight: 800; margin-bottom: 0;
    background: linear-gradient(90deg, #F5B301, #FF7A00);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
}
.alt {color: #7F8AA0; font-size: .8rem; margin-bottom: .8rem;}
</style>
""", unsafe_allow_html=True)

# ---------- AYARLAR ----------
COINLER = {
    "bitcoin": "BTC", "ethereum": "ETH", "solana": "SOL", "binancecoin": "BNB",
    "ripple": "XRP", "cardano": "ADA", "dogecoin": "DOGE", "avalanche-2": "AVAX",
    "chainlink": "LINK", "the-open-network": "TON", "polkadot": "DOT", "litecoin": "LTC",
}
DOVIZ = {
    "Dolar/TL": "USDTRY=X", "Euro/TL": "EURTRY=X",
    "Sterlin/TL": "GBPTRY=X", "İsviçre Frankı/TL": "CHFTRY=X",
}
OZ_GRAM = 31.1035
HABER_SORGULARI = {
    "Ekonomi": "borsa OR dolar OR altın OR faiz",
    "Kripto": "bitcoin OR kripto",
}
# EVDS: TL mevduat faizi (akım, %). Sıra EVDS'teki listeye göre varsayıldı.
TCMB_SERILER = {
    "TP.TRY.MT01": "1 aya kadar",
    "TP.TRY.MT02": "3 aya kadar",
    "TP.TRY.MT03": "6 aya kadar",
    "TP.TRY.MT04": "1 yıla kadar",
    "TP.TRY.MT05": "1 yıl ve üzeri",
    "TP.TRY.MT06": "Toplam",
}
PERIYOTLAR = {"1 ay": "1mo", "3 ay": "3mo", "6 ay": "6mo", "1 yıl": "1y"}

# ---------- VERİ FONKSİYONLARI ----------
@st.cache_data(ttl=120)
def kripto():
    r = requests.get(
        "https://api.coingecko.com/api/v3/coins/markets",
        params={"vs_currency": "usd", "ids": ",".join(COINLER),
                "price_change_percentage": "24h"},
        timeout=15,
    )
    r.raise_for_status()
    df = pd.DataFrame(r.json())
    df["Sembol"] = df["id"].map(COINLER)
    df = df.rename(columns={"current_price": "Fiyat ($)",
                            "price_change_percentage_24h": "24s %",
                            "market_cap": "Piyasa Değeri"})
    return df[["Sembol", "Fiyat ($)", "24s %", "Piyasa Değeri"]]

@st.cache_data(ttl=600)
def kripto_gecmis(coin_id, gun):
    r = requests.get(
        f"https://api.coingecko.com/api/v3/coins/{coin_id}/market_chart",
        params={"vs_currency": "usd", "days": gun}, timeout=15)
    r.raise_for_status()
    p = pd.DataFrame(r.json()["prices"], columns=["t", "Fiyat ($)"])
    p["Tarih"] = pd.to_datetime(p["t"], unit="ms")
    return p.set_index("Tarih")[["Fiyat ($)"]]

@st.cache_data(ttl=300)
def son_fiyat(sembol):
    h = yf.Ticker(sembol).history(period="5d")["Close"].dropna()
    return float(h.iloc[-1]), float(h.iloc[-1] / h.iloc[-2] * 100 - 100)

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

@st.cache_data(ttl=1800)
def haber(sorgu):
    url = ("https://news.google.com/rss/search?q=" + requests.utils.quote(sorgu)
           + "+when:1d&hl=tr&gl=TR&ceid=TR:tr")
    return feedparser.parse(url).entries[:15]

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
    son_hata = None
    df = None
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

def kart(etiket, deger, degisim=None):
    st.metric(etiket, deger, None if degisim is None else f"{degisim:+.2f}%")

def kart_izgara(kartlar, sutun=2):
    for i in range(0, len(kartlar), sutun):
        cols = st.columns(sutun)
        for col, (e, d, c) in zip(cols, kartlar[i:i + sutun]):
            with col:
                kart(e, d, c)

# ---------- ARAYÜZ ----------
st.markdown('<p class="baslik">📈 Piyasa Paneli</p>', unsafe_allow_html=True)
st.markdown(
    '<p class="alt">Son yenileme: '
    + pd.Timestamp.now(tz="Europe/Istanbul").strftime("%d.%m.%Y %H:%M") + "</p>",
    unsafe_allow_html=True)

sek = st.tabs(["Özet", "Kripto", "Altın/Gümüş", "Döviz", "Borsa", "Faiz", "Haber"])

# Ortak veriler
try:
    usdtry, usdtry_d = son_fiyat("USDTRY=X")
    ons_alt, ons_alt_d = son_fiyat("GC=F")
    ons_gum, ons_gum_d = son_fiyat("SI=F")
    gram_alt = ons_alt * usdtry / OZ_GRAM
    gram_gum = ons_gum * usdtry / OZ_GRAM
    veri_ok = True
except Exception as e:
    veri_ok = False
    st.error(f"Döviz/altın verisi alınamadı: {e}")

# --- Özet
with sek[0]:
    ozet = []
    try:
        k = kripto()
        for s in ["BTC", "ETH"]:
            satir = k[k.Sembol == s].iloc[0]
            ozet.append((f"{s} ($)", f"{satir['Fiyat ($)']:,.0f}", satir["24s %"]))
    except Exception as e:
        st.warning(f"Kripto alınamadı: {e}")
    if veri_ok:
        ozet.append(("Dolar/TL", f"{usdtry:.2f}", usdtry_d))
        try:
            eur, eur_d = son_fiyat("EURTRY=X")
            ozet.append(("Euro/TL", f"{eur:.2f}", eur_d))
        except Exception:
            pass
        ozet.append(("Gram altın (₺)", f"{gram_alt:,.0f}", ons_alt_d))
        ozet.append(("Gram gümüş (₺)", f"{gram_gum:,.2f}", ons_gum_d))
    try:
        bist, bist_d = son_fiyat("XU100.IS")
        ozet.append(("BIST 100", f"{bist:,.0f}", bist_d))
    except Exception:
        pass
    kart_izgara(ozet)

# --- Kripto
with sek[1]:
    try:
        df = kripto()
        st.dataframe(
            df.style.format({"Fiyat ($)": "{:,.4f}", "24s %": "{:+.2f}%",
                             "Piyasa Değeri": "{:,.0f}"}),
            hide_index=True, use_container_width=True)
    except Exception as e:
        st.error(f"Kripto verisi alınamadı: {e}")

    st.subheader("Fiyat grafiği")
    secim = st.selectbox("Coin", list(COINLER.values()), index=0)
    gun = st.radio("Süre", [7, 30, 90, 365], index=1, horizontal=True,
                   format_func=lambda x: f"{x} gün", key="kripto_gun")
    coin_id = {v: k for k, v in COINLER.items()}[secim]
    try:
        st.line_chart(kripto_gecmis(coin_id, gun))
    except Exception as e:
        st.warning(f"Grafik alınamadı (CoinGecko limiti olabilir, biraz sonra dene): {e}")

# --- Altın/Gümüş
with sek[2]:
    if veri_ok:
        kart_izgara([
            ("Gram altın (₺)", f"{gram_alt:,.0f}", ons_alt_d),
            ("Gram gümüş (₺)", f"{gram_gum:,.2f}", ons_gum_d),
            ("Ons altın ($)", f"{ons_alt:,.2f}", ons_alt_d),
            ("Ons gümüş ($)", f"{ons_gum:,.2f}", ons_gum_d),
        ])
        st.caption("Gram fiyat = ons × USD/TRY ÷ 31,1035. Serbest piyasa/kuyumcu fiyatından farklı olabilir.")

    st.subheader("Gram fiyat grafiği")
    metal = st.radio("Metal", ["Altın", "Gümüş"], horizontal=True, key="metal")
    per = st.radio("Süre", list(PERIYOTLAR), index=1, horizontal=True, key="metal_per")
    try:
        st.line_chart(gram_gecmis("GC=F" if metal == "Altın" else "SI=F", PERIYOTLAR[per]))
    except Exception as e:
        st.warning(f"Grafik alınamadı: {e}")

# --- Döviz
with sek[3]:
    kartlar = []
    for ad, kod in DOVIZ.items():
        try:
            f, d = son_fiyat(kod)
            kartlar.append((ad, f"{f:.3f}", d))
        except Exception:
            pass
    kart_izgara(kartlar)

    st.subheader("Kur grafiği")
    dsec = st.selectbox("Kur", list(DOVIZ), index=0)
    dper = st.radio("Süre", list(PERIYOTLAR), index=1, horizontal=True, key="doviz_per")
    try:
        st.line_chart(gecmis(DOVIZ[dsec], PERIYOTLAR[dper]))
    except Exception as e:
        st.warning(f"Grafik alınamadı: {e}")

# --- Borsa
with sek[4]:
    st.caption("Yahoo Finance verisi, ~15 dk gecikmeli. Hisse kodlarını istediğin gibi değiştir.")
    kodlar = st.text_input("Hisse kodları (virgülle)", "THYAO.IS, ASELS.IS, GARAN.IS, XU100.IS")
    satirlar = []
    for kod in [x.strip() for x in kodlar.split(",") if x.strip()]:
        try:
            f, d = son_fiyat(kod)
            satirlar.append({"Kod": kod, "Fiyat": f, "Günlük %": d})
        except Exception:
            satirlar.append({"Kod": kod, "Fiyat": None, "Günlük %": None})
    st.dataframe(pd.DataFrame(satirlar), hide_index=True, use_container_width=True)

# --- Faiz
with sek[5]:
    st.subheader("ABD (Fed) faizi")
    try:
        ff = fed_faizi()
        st.metric("Fed fonlama faizi (%)", f"{ff.iloc[-1, 1]:.2f}")
        st.line_chart(ff.set_index(ff.columns[0]))
    except Exception as e:
        st.warning(f"Fed verisi alınamadı: {e}")
    try:
        st.metric("ABD 10 yıllık tahvil (%)", f"{son_fiyat('^TNX')[0]:.2f}")
    except Exception:
        pass

    st.subheader("Türkiye")
    pf = st.secrets.get("POLITIKA_FAIZI", "")
    if pf:
        st.metric("TCMB politika faizi (%)", pf)
        st.caption("Son karar tarihi: " + str(st.secrets.get("POLITIKA_TARIHI", "-")))

    st.markdown("**TL mevduat faizleri (TCMB/EVDS, akım, %)**")
    anahtar = st.secrets.get("EVDS_KEY", "")
    if anahtar:
        try:
            t = tcmb_faiz(anahtar)
            veri_sutunlari = [c for c in t.columns if c != "Tarih"]
            son = t.dropna(how="all", subset=veri_sutunlari).iloc[-1]
            st.caption(f"Son veri: {son['Tarih']:%d.%m.%Y}")
            kart_izgara([(ad, f"{son[ad]:.2f}", None) for ad in veri_sutunlari])
            st.line_chart(t.set_index("Tarih")[["3 aya kadar", "Toplam"]])
            with st.expander("Tablo"):
                st.dataframe(t.sort_values("Tarih", ascending=False).head(12),
                             hide_index=True, use_container_width=True)
        except Exception as e:
            st.warning(f"TCMB verisi alınamadı: {e}")
    else:
        st.info("EVDS API anahtarı eklenmemiş (Secrets'a EVDS_KEY yaz).")

# --- Haber
with sek[6]:
    for baslik, sorgu in HABER_SORGULARI.items():
        st.subheader(baslik)
        try:
            for e in haber(sorgu):
                st.markdown(f"- [{e.title}]({e.link})")
        except Exception as ex:
            st.warning(f"Haber alınamadı: {ex}")
