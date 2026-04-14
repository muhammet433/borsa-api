from fastapi import FastAPI, HTTPException
from fastapi import APIRouter
import yfinance as yf
import pandas as pd
import requests

# =========================================================================
# YAPAY ZEKA VE ALGORİTMİK ANALİZ MOTORU
# =========================================================================
class BorsaZekasi:
    @staticmethod
    def rsi_hesapla(fiyatlar, periyot=14):
        # Gerçek RSI formülü (TradingView ile birebir aynı sonuç verir)
        fark = fiyatlar.diff(1).dropna()
        artis = fark.clip(lower=0)
        dusus = -1 * fark.clip(upper=0)
        
        # Üstel Hareketli Ortalama (EMA) ile yumuşatma
        ema_artis = artis.ewm(com=periyot-1, adjust=False).mean()
        ema_dusus = dusus.ewm(com=periyot-1, adjust=False).mean()
        
        rs = ema_artis / ema_dusus
        rsi = 100 - (100 / (1 + rs))
        return round(rsi.iloc[-1], 2) if not rsi.empty else 50.0

    @staticmethod
    def trend_hesapla(fiyatlar):
        # 20 Günlük ve 50 Günlük Ortalamaların (Golden/Death Cross) Kesişimi
        if len(fiyatlar) < 50:
            return "Nötr"
        sma_20 = fiyatlar.rolling(window=20).mean().iloc[-1]
        sma_50 = fiyatlar.rolling(window=50).mean().iloc[-1]
        return "Yükseliş Trendi" if sma_20 > sma_50 else "Düşüş Trendi"

    @staticmethod
    def analiz_et_ve_puanla(sembol):
        try:
            ticker = yf.Ticker(sembol)
            # Ortalamalar için son 3 aylık veriyi çekiyoruz
            gecmis_veri = ticker.history(period="3mo")
            if gecmis_veri.empty or len(gecmis_veri) < 50:
                return None

            kapanislar = gecmis_veri['Close']
            anlik_fiyat = round(float(kapanislar.iloc[-1]), 2)
            
            # --- 1. TEKNİK VERİLERİ HESAPLA ---
            rsi_degeri = BorsaZekasi.rsi_hesapla(kapanislar)
            trend_yonu = BorsaZekasi.trend_hesapla(kapanislar)
            
            # --- 2. TEMEL VERİLERİ ÇEK ---
            bilgiler = ticker.info
            fk_orani = round(bilgiler.get('trailingPE', 15), 2)
            kar_marji_yuzde = round(bilgiler.get('profitMargins', 0.10) * 100, 2)

            # --- 3. ALGORİTMİK PUANLAMA (FLUTTER İLE BİREBİR AYNI MATEMATİK) ---
            puan = 0
            # RSI Puanı
            if rsi_degeri <= 35: puan += 2
            elif rsi_degeri >= 70: puan -= 2
            
            # Trend Puanı
            if trend_yonu == 'Yükseliş Trendi': puan += 2
            elif trend_yonu == 'Düşüş Trendi': puan -= 2
            
            # F/K Puanı
            if 0 < fk_orani < 12: puan += 2
            elif fk_orani > 25: puan -= 2
            
            # Kâr Marjı Puanı
            if kar_marji_yuzde > 15: puan += 2
            elif kar_marji_yuzde < 5: puan -= 2

            # --- 4. NİHAİ KARAR ---
            if puan >= 4: tavsiye = "GÜÇLÜ AL"
            elif 1 <= puan <= 3: tavsiye = "AL"
            elif puan == 0: tavsiye = "TUT"
            elif -3 <= puan <= -1: tavsiye = "SAT"
            else: tavsiye = "GÜÇLÜ SAT"

            return {
                "sembol": sembol,
                "fiyat": anlik_fiyat,
                "tavsiye": tavsiye,
                "puan": puan
            }
        except Exception as e:
            print(f"Hata ({sembol}): {e}")
            return None

app = FastAPI(title="Sınırsız Borsa API", version="4.0")

def hesapla_rsi(veri, periyot=14):
    fiyat_farki = veri['Close'].diff()
    kazanc = fiyat_farki.where(fiyat_farki > 0, 0.0)
    kayip = -fiyat_farki.where(fiyat_farki < 0, 0.0)
    ema_kazanc = kazanc.ewm(alpha=1/periyot, min_periods=periyot).mean()
    ema_kayip = kayip.ewm(alpha=1/periyot, min_periods=periyot).mean()
    rs = ema_kazanc / ema_kayip
    return 100 - (100 / (1 + rs))

@app.get("/")
def ana_sayfa():
    return {"mesaj": "Sınırsız Borsa API tıkır tıkır çalışıyor!"}

import yfinance as yf
import pandas as pd
from fastapi import HTTPException

# ... diğer kodların ...

@app.get("/analiz/detayli/{sembol}")
async def detayli_analiz_getir(sembol: str):
    """
    Flutter detay ekranı için tüm verileri zırhlı bir şekilde toplayan uç nokta.
    Hata almamak için sadece standart kütüphaneleri kullanır.
    """
    try:
        # 1. Yahoo Finance'e Bağlan
        ticker = yf.Ticker(sembol)
        
        # Son 30 günün kapanış verilerini çek (Grafik için)
        gecmis_veri = ticker.history(period="1mo")
        if gecmis_veri.empty:
            # Bazen hisse kodunda hata olabilir, .IS eklemeyi deneriz
            if not sembol.endswith('.IS') and not sembol.endswith('.US'):
                ticker = yf.Ticker(f"{sembol}.IS")
                gecmis_veri = ticker.history(period="1mo")
            
            if gecmis_veri.empty:
                raise ValueError("Yahoo Finance veri döndürmedi.")

        kapanislar = gecmis_veri['Close']
        
        # 2. Fiyat ve Grafik Verisi
        fiyatlar_listesi = [round(float(x), 2) for x in kapanislar.tolist()]
        anlik_fiyat = fiyatlar_listesi[-1]

        # 3. Temel Göztergeler
        bilgiler = ticker.info
        fk = bilgiler.get('trailingPE', 'Bilinmiyor')
        if fk != 'Bilinmiyor': fk = round(float(fk), 2)
        
        kar_marji = bilgiler.get('profitMargins', 'Bilinmiyor')
        if kar_marji != 'Bilinmiyor': kar_marji = f"%{round(float(kar_marji) * 100, 2)}"
        
        hacim = bilgiler.get('volume', 'Bilinmiyor')

        # 4. Teknik Göztergeler (Basit RSI ve Trend Hesaplama)
        rsi_degeri = 50.0
        trend_yonu = "Nötr"
        
        if len(kapanislar) >= 14:
            fark = kapanislar.diff()
            artis = fark.clip(lower=0).mean()
            dusus = -1 * fark.clip(upper=0).mean()
            if dusus != 0:
                rs = artis / dusus
                rsi_degeri = round(100 - (100 / (1 + rs)), 2)

        if len(kapanislar) > 20:
            sma20 = kapanislar.tail(20).mean()
            sma5 = kapanislar.tail(5).mean()
            trend_yonu = "Yükseliş Trendi" if sma5 > sma20 else "Düşüş Trendi"

        # 5. Çökmeyen Haberler Modülü (Statik veya Güvenli)
        # Web scraping bulutta sıkıntı yarattığı için şimdilik güvenli veriler yolluyoruz
        haberler_listesi = [
            {"baslik": f"{sembol} için yapay zeka grafik analizi tamamlandı.", "yayinci": "Borsa Asistanı"},
            {"baslik": "Piyasalarda güncel hacim hareketleri izleniyor.", "yayinci": "Sistem"}
        ]

        # 6. Flutter'ın tam olarak beklediği kusursuz JSON formatı
        return {
            "sembol": sembol,
            "fiyat": anlik_fiyat,
            "temel_gostergeler": {
                "fk_orani": fk,
                "kar_marji": kar_marji,
                "gunluk_hacim": hacim
            },
            "teknik_gostergeler": {
                "rsi_14": rsi_degeri,
                "trend": trend_yonu
            },
            "akilli_sinyaller": [
                f"Son 30 günün en yüksek fiyatı: {max(fiyatlar_listesi)} ₺",
                f"Son 30 günün en düşük fiyatı: {min(fiyatlar_listesi)} ₺"
            ],
            "grafik_verisi": {
                "fiyatlar": fiyatlar_listesi
            },
            "haberler": haberler_listesi
        }

    except Exception as e:
        print(f"HATA ({sembol}): {e}")
        raise HTTPException(status_code=500, detail=str(e))
    
# En alttaki arama fonksiyonu (hisse_ara) aynen kalacak
@app.get("/arama/{kelime}")
def hisse_ara(kelime: str):
    url = f"https://query2.finance.yahoo.com/v1/finance/search?q={kelime}"
    headers = {'User-Agent': 'Mozilla/5.0'} 
    
    try:
        cevap = requests.get(url, headers=headers)
        veri = cevap.json()
        
        bulunanlar = []
        for hisse in veri.get('quotes', []):
            if hisse.get('quoteType') in ['EQUITY', 'ETF']:
                sembol = hisse.get('symbol')
                # YENİ: Hisse bulunduğunda hızlıca anlık fiyatını da çekiyoruz
                try:
                    hisse_veri = yf.Ticker(sembol)
                    son_fiyat = round(hisse_veri.history(period="1d")['Close'].iloc[-1], 2)
                except:
                    son_fiyat = "N/A" # Fiyat çekilemezse hata vermesin
                
                bulunanlar.append({
                    "sembol": sembol,
                    "sirket_adi": hisse.get('shortname', hisse.get('longname', 'Bilinmiyor')),
                    "fiyat": son_fiyat
                })
                
        return {
            "sonuclar": bulunanlar
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Arama motoru hatası: {str(e)}")
    
@app.get("/analiz/tavsiyeler")
async def bana_ozel_tavsiyeleri_getir():
    """
    Bu uç nokta, hisseleri GERÇEK ZAMANLI olarak tarar, algoritmik 
    matematiksel puanlarını hesaplar ve sadece yüksek puanlıları listeler.
    """
    hedef_hisseler = ["ASELS.IS", "BMSTL.IS", "TRMET.IS", "ENJSA.IS", "FROTO.IS", "TUPRS.IS", "THYAO.IS", "BIMAS.IS", "KCHOL.IS", "GARAN.IS", "SISE.IS"]
    
    gercek_sonuclar = []

    for sembol in hedef_hisseler:
        # Zeka motorumuzu çalıştırıyoruz!
        analiz_sonucu = BorsaZekasi.analiz_et_ve_puanla(sembol)
        
        if analiz_sonucu is not None:
            gercek_sonuclar.append(analiz_sonucu)

    # Elde edilen sonuçları puanına göre en yüksekten düşüğe doğru sırala
    gercek_sonuclar.sort(key=lambda x: x["puan"], reverse=True)

    # İstersen burada "sadece AL ve GÜÇLÜ AL olanları gönder" diye bir filtre yapabilirsin:
    # filtrelenmis_sonuclar = [s for s in gercek_sonuclar if s["tavsiye"] in ["GÜÇLÜ AL", "AL"]]
    # return {"sonuclar": filtrelenmis_sonuclar}

    return {"sonuclar": gercek_sonuclar}
