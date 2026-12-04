import io
import requests
import pandas as pd
import streamlit as st
import yfinance as yf
import feedparser
from streamlit_autorefresh import st_autorefresh

st.set_page_config(page_title="Piyasa Paneli", page_icon="📈", layout="wide")
st_autorefresh(interval=5 * 60 * 1000, key="yenile")  # 5 dk'da bir sayfa yenilenir

# ---------- AYARLAR ----------
COINLER = {
    "bitcoin": "BTC", "ethereum": "ETH", "solana": "SOL", "binancecoin": "BNB",
    "ripple": "XRP", "cardano": "ADA", "dogecoin": "DOGE", "avalanche-2": "AVAX",
    "chainlink": "LINK", "the-open-network": "TON", "polkadot": "DOT", "litecoin": "LTC",
}
OZ_GRAM = 31.1035
HABER_SORGULARI = {
    "Ekonomi": "borsa OR dolar OR altın OR faiz",
    "Kripto": "bitcoin OR kripto",
}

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

@st.cache_data(ttl=300)
def son_fiyat(sembol):
    h = yf.Ticker(sembol).history(period="5d")["Close"].dropna()
    return float(h.iloc[-1]), float(h.iloc[-1] / h.iloc[-2] * 100 - 100)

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
def tcmb_faiz(seri, anahtar):
    r = requests.get(
        "https://evds2.tcmb.gov.tr/service/evds/",
        params={"series": seri, "startDate": "01-01-2024",
                "endDate": pd.Timestamp.today().strftime("%d-%m-%Y"),
                "type": "json"},
        headers={"key": anahtar}, timeout=20,
    )
    r.raise_for_status()
    return pd.DataFrame(r.json()["items"])

def kart(etiket, deger, degisim=None):
    st.metric(etiket, deger, None if degisim is None else f"{degisim:+.2f}%")

# ---------- ARAYÜZ ----------
st.title("📈 Piyasa Paneli")
st.caption("Son yenileme: " + pd.Timestamp.now(tz="Europe/Istanbul").strftime("%d.%m.%Y %H:%M"))

sek = st.tabs(["Özet", "Kripto", "Altın/Gümüş", "Borsa", "Faiz", "Haber"])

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

with sek[0]:
    c1, c2 = st.columns(2)
    try:
        k = kripto()
        btc = k[k.Sembol == "BTC"].iloc[0]
        with c1: kart("Bitcoin ($)", f"{btc['Fiyat ($)']:,.0f}", btc["24s %"])
    except Exception as e:
        st.warning(f"Kripto alınamadı: {e}")
    if veri_ok:
        with c2: kart("Dolar/TL", f"{usdtry:.2f}", usdtry_d)
        c3, c4 = st.columns(2)
        with c3: kart("Gram altın (₺)", f"{gram_alt:,.0f}", ons_alt_d)
        with c4: kart("Ons altın ($)", f"{ons_alt:,.0f}", ons_alt_d)
    try:
        bist, bist_d = son_fiyat("XU100.IS")
        kart("BIST 100", f"{bist:,.0f}", bist_d)
    except Exception:
        pass

with sek[1]:
    try:
        df = kripto()
        st.dataframe(
            df.style.format({"Fiyat ($)": "{:,.4f}", "24s %": "{:+.2f}%",
                             "Piyasa Değeri": "{:,.0f}"}),
            hide_index=True, use_container_width=True)
    except Exception as e:
        st.error(f"Kripto verisi alınamadı: {e}")

with sek[2]:
    if veri_ok:
        a, b = st.columns(2)
        with a:
            kart("Gram altın (₺)", f"{gram_alt:,.0f}", ons_alt_d)
            kart("Ons altın ($)", f"{ons_alt:,.2f}", ons_alt_d)
        with b:
            kart("Gram gümüş (₺)", f"{gram_gum:,.2f}", ons_gum_d)
            kart("Ons gümüş ($)", f"{ons_gum:,.2f}", ons_gum_d)
        st.caption("Gram fiyat = ons × USD/TRY ÷ 31,1035. Serbest piyasa/kuyumcu fiyatından farklı olabilir.")

with sek[3]:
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

with sek[4]:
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

    st.subheader("Türkiye (TCMB)")
    anahtar = st.secrets.get("EVDS_KEY", "")
    seri = st.secrets.get("EVDS_SERI", "")
    if anahtar and seri:
        try:
            t = tcmb_faiz(seri, anahtar)
            st.dataframe(t.tail(12), hide_index=True)
        except Exception as e:
            st.warning(f"TCMB verisi alınamadı: {e}")
    else:
        st.info("TCMB faizi için EVDS API anahtarı ve seri kodu gerekiyor "
                "(secrets'a EVDS_KEY ve EVDS_SERI ekle).")

with sek[5]:
    for baslik, sorgu in HABER_SORGULARI.items():
        st.subheader(baslik)
        try:
            for e in haber(sorgu):
                st.markdown(f"- [{e.title}]({e.link})")
        except Exception as ex:
            st.warning(f"Haber alınamadı: {ex}")
