
import streamlit as st
import pandas as pd
import numpy as np
import yfinance as yf
from datetime import datetime, timedelta
import plotly.graph_objects as go
import plotly.express as px
import warnings
warnings.filterwarnings("ignore")

# Konfiguration der Streamlit-Seite
st.set_page_config(
    page_title="📈 Börsenprofi Max Trader",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

class TickerLoader:
    """Lädt die Tickerlisten von Wikipedia"""
    @staticmethod
    @st.cache_data(ttl=3600)  # Cache für 1 Stunde
    def nasdaq100():
        try:
            url = "https://en.wikipedia.org/wiki/NASDAQ-100"
            return pd.read_html(url)[4]["Ticker"].dropna().tolist()
        except:
            return ["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA"]  # Fallback

    @staticmethod
    @st.cache_data(ttl=3600)
    def sp500():
        try:
            url = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
            return pd.read_html(url)[0]["Symbol"].dropna().tolist()
        except:
            return ["AAPL", "MSFT", "JPM", "V", "UNH"]  # Fallback

    @staticmethod
    @st.cache_data(ttl=3600)
    def spi():
        try:
            url = "https://en.wikipedia.org/wiki/Swiss_Performance_Index"
            tickers = pd.read_html(url)[2]["Ticker"].dropna().tolist()
            return [t + ".SW" for t in tickers]
        except:
            return ["NESN.SW", "ROG.SW", "NOVN.SW"]  # Fallback

class ShortTermPotentialScanner:
    def __init__(self):
        self.tickers = (
            TickerLoader.nasdaq100()
            + TickerLoader.sp500()
            + TickerLoader.spi()
        )

    @staticmethod
    def rsi(series, period=14):
        delta = series.diff()
        gain = (delta.clip(lower=0)).rolling(period).mean()
        loss = (-delta.clip(upper=0)).rolling(period).mean()
        rs = gain / loss
        return 100 - (100 / (1 + rs))

    @st.cache_data(ttl=300)  # Cache für 5 Minuten
    def fetch_indicators(_self, ticker):
        try:
            df = yf.download(ticker, period="3mo", interval="1d", progress=False)
            if df.empty or len(df) < 25:
                return None

            df["RSI"] = _self.rsi(df["Close"])
            df["MA20"] = df["Close"].rolling(20).mean()
            df["MA50"] = df["Close"].rolling(50).mean()

            latest = df.iloc[-1]
            if np.isnan(latest["MA20"]) or np.isnan(latest["RSI"]):
                return None

            close = latest["Close"]
            ma20 = latest["MA20"]
            ma50 = latest["MA50"]
            rsi = latest["RSI"]
            volume = latest["Volume"]

            # Berechne erwartetes Aufhol-Potenzial
            potential = 0.0
            signal = "🟡 Neutral"

            if rsi < 35 and close < ma20:
                potential = (ma20 - close) / close * 100
                signal = "🟢 Kaufchance"
            elif rsi > 70:
                signal = "🔴 Überkauft"
            elif close > ma50 and rsi > 50:
                signal = "🟢 Aufwärtstrend"

            return {
                "Ticker": ticker,
                "Close": round(close, 2),
                "MA20": round(ma20, 2),
                "MA50": round(ma50, 2),
                "RSI": round(rsi, 1),
                "Volume": int(volume),
                "Potential_%": round(potential, 2),
                "Signal": signal,
                "Chart_Data": df.tail(30)  # Letzte 30 Tage für Chart
            }
        except Exception:
            return None

    def build_report(self, top_n=10):
        rows = []
        progress_bar = st.progress(0)
        status_text = st.empty()

        total_tickers = len(self.tickers)

        for i, ticker in enumerate(self.tickers):
            status_text.text(f"Scanne {ticker} ({i+1}/{total_tickers})")
            progress_bar.progress((i + 1) / total_tickers)

            info = self.fetch_indicators(ticker)
            if info and info["Potential_%"] > 0:
                rows.append(info)

        progress_bar.empty()
        status_text.empty()

        if not rows:
            return None

        df = pd.DataFrame(rows)
        return df.sort_values("Potential_%", ascending=False).head(top_n)

def create_chart(chart_data, ticker):
    """Erstellt einen Candlestick-Chart mit Indikatoren"""
    fig = go.Figure()

    # Candlestick Chart
    fig.add_trace(go.Candlestick(
        x=chart_data.index,
        open=chart_data['Open'],
        high=chart_data['High'],
        low=chart_data['Low'],
        close=chart_data['Close'],
        name=ticker
    ))

    # MA20 und MA50
    fig.add_trace(go.Scatter(
        x=chart_data.index,
        y=chart_data['MA20'],
        mode='lines',
        name='MA20',
        line=dict(color='orange', width=2)
    ))

    fig.add_trace(go.Scatter(
        x=chart_data.index,
        y=chart_data['MA50'],
        mode='lines',
        name='MA50',
        line=dict(color='blue', width=2)
    ))

    fig.update_layout(
        title=f"{ticker} - Kursverlauf mit Indikatoren",
        yaxis_title="Preis",
        xaxis_title="Datum",
        height=400,
        showlegend=True
    )

    return fig

def main():
    # Header
    st.title("📈 Börsenprofi Max Trader")
    st.markdown("### 🎯 Top 10 Aktien mit kurzfristigem Kurspotenzial")
    st.markdown(f"**Letztes Update:** {datetime.now().strftime('%d.%m.%Y %H:%M')} Uhr")

    # Sidebar
    st.sidebar.title("⚙️ Einstellungen")
    top_n = st.sidebar.slider("Anzahl Top-Aktien", 5, 20, 10)
    auto_refresh = st.sidebar.checkbox("Auto-Refresh (5 Min)", value=False)

    if auto_refresh:
        st.rerun()

    # Scanner initialisieren
    scanner = ShortTermPotentialScanner()

    # Scan-Button
    if st.button("🔍 Märkte scannen", type="primary"):
        with st.spinner("Scanne alle Märkte..."):
            report = scanner.build_report(top_n)

            if report is None or report.empty:
                st.warning("⚠️ Keine überverkauften Setups gefunden.")
                return

            # Haupttabelle
            st.subheader("🏆 Top-Chancen sortiert nach Potenzial")

            # Formatierte Tabelle
            display_df = report[["Ticker", "Close", "RSI", "Potential_%", "Signal"]].copy()
            display_df.columns = ["Ticker", "Kurs", "RSI", "Potenzial %", "Signal"]

            st.dataframe(
                display_df,
                use_container_width=True,
                hide_index=True
            )

            # Detailansicht
            st.subheader("📊 Detailanalyse")

            # Tabs für Top 3
            if len(report) >= 3:
                tab1, tab2, tab3 = st.tabs([
                    f"#{1} {report.iloc[0]['Ticker']}", 
                    f"#{2} {report.iloc[1]['Ticker']}", 
                    f"#{3} {report.iloc[2]['Ticker']}"
                ])

                for i, tab in enumerate([tab1, tab2, tab3]):
                    with tab:
                        row = report.iloc[i]

                        col1, col2 = st.columns([2, 1])

                        with col1:
                            # Chart
                            chart = create_chart(row["Chart_Data"], row["Ticker"])
                            st.plotly_chart(chart, use_container_width=True)

                        with col2:
                            # Kennzahlen
                            st.metric("Aktueller Kurs", f"{row['Close']} $")
                            st.metric("Potenzial", f"{row['Potential_%']}%", 
                                    delta=f"+{row['Potential_%']}%")
                            st.metric("RSI", f"{row['RSI']}")
                            st.metric("MA20", f"{row['MA20']} $")

                            # Signal
                            st.markdown(f"**Signal:** {row['Signal']}")

                            # Börsenprofi-Kommentar
                            if row['Potential_%'] > 5:
                                comment = "🔥 Starkes Rebound-Potenzial! Überverkauft unter MA20."
                            elif row['Potential_%'] > 3:
                                comment = "💡 Solide Chance auf kurzfristige Erholung."
                            else:
                                comment = "⚡ Moderate Aufholchance erkennbar."

                            st.info(f"**Max Trader sagt:** {comment}")

            # Download-Button für Excel
            excel_data = report[["Ticker", "Close", "RSI", "MA20", "Potential_%", "Signal"]]
            csv = excel_data.to_csv(index=False)
            st.download_button(
                label="📥 Report als CSV herunterladen",
                data=csv,
                file_name=f"boersenprofi_report_{datetime.now().strftime('%Y%m%d')}.csv",
                mime="text/csv"
            )

    # Footer
    st.markdown("---")
    st.markdown("**Max Trader** - 15+ Jahre Börsenerfahrung | Kurzfristige Momentum-Strategien")

if __name__ == "__main__":
    main()
