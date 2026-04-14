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

@app.get("/analiz/detayli/{hisse_kodu}")
def detayli_analiz_getir(hisse_kodu: str):
    try:
        hisse = yf.Ticker(hisse_kodu.upper())
        veri = hisse.history(period="6mo")
        info = hisse.info 
        
        if veri.empty:
            raise HTTPException(status_code=404, detail="Hisse senedi bulunamadı.")
            
        veri['SMA_20'] = veri['Close'].rolling(window=20).mean()
        veri['SMA_50'] = veri['Close'].rolling(window=50).mean()
        veri['RSI_14'] = hesapla_rsi(veri)
        
        son_gun = veri.iloc[-1].fillna(0)
        anlik_fiyat = son_gun['Close']
        sma_20 = son_gun['SMA_20']
        sma_50 = son_gun['SMA_50']
        rsi = son_gun['RSI_14']
        gunluk_hacim = int(son_gun['Volume'])
        sirket_adi = info.get('longName', hisse_kodu.upper())
        ortalama_hacim = info.get('averageVolume', "Bilinmiyor")
        
        # --- GÜVENLİ TEMEL VERİ HESAPLAMASI ---
        kar_marji_ham = info.get('profitMargins')
        # Eğer veri gelmezse veya None gelirse çökme, 'Bilinmiyor' yaz geç
        kar_marji = f"%{round(kar_marji_ham * 100, 2)}" if kar_marji_ham is not None else "Bilinmiyor"
        
        fk_orani_ham = info.get('trailingPE')
        fk_orani = round(fk_orani_ham, 2) if fk_orani_ham is not None else "Bilinmiyor"
        
        # Hacim verisinde bazen NaN (Sayı değil) gelebilir, bunu da güvenlik altına alıyoruz
        try:
            gunluk_hacim = int(son_gun['Volume'])
        except:
            gunluk_hacim = 0
            
        gecmis_fiyatlar = veri['Close'].tail(30).round(2).tolist()
        tarihler = veri.index[-30:].strftime('%Y-%m-%d').tolist()

        # --- YENİ: HABERLERİ ÇEKME ---
        haberler_ham = hisse.news[:3] 
        haber_listesi = []
        for h in haberler_ham:
            if isinstance(h, dict):
                baslik = h.get('title')
                if not baslik and 'content' in h and isinstance(h['content'], dict):
                    baslik = h['content'].get('title')
                yayinci = h.get('publisher', 'Bilinmeyen Kaynak')
                if baslik:
                    haber_listesi.append({"baslik": baslik, "yayinci": yayinci})

        # --- YENİ: KOTASIZ VE SINIRSIZ ALGORİTMİK YORUM MOTORU ---
        algoritmik_yorum = f"{sirket_adi} hissesi şu an {anlik_fiyat:.2f} ₺ seviyesinden işlem görüyor. "
        
        teknik_durum = "Nötr"
        if rsi > 70:
            teknik_durum = "Aşırı Alım"
            algoritmik_yorum += "RSI göstergesi 70'in üzerinde (Aşırı Alım) olduğu için kısa vadeli kâr satışlarına karşı dikkatli olunmalıdır. "
        elif rsi < 30:
            teknik_durum = "Aşırı Satım"
            algoritmik_yorum += "RSI göstergesi 30'un altında (Aşırı Satım) seyrediyor, bu durum tepki alımlarının gelebileceğine işaret edebilir. "
        else:
            algoritmik_yorum += "RSI göstergesi şu an dengeli bir bölgede bulunuyor. "

        if sma_20 > sma_50:
            trend_durumu = "Yükseliş Trendi"
            algoritmik_yorum += "20 günlük hareketli ortalama, 50 günlük ortalamanın üzerinde; genel trend pozitif görünümünü koruyor."
        else:
            trend_durumu = "Düşüş Trendi"
            algoritmik_yorum += "20 günlük hareketli ortalama, 50 günlük ortalamanın altında kaldığı için hisse üzerindeki baskı devam edebilir."

# --- AKILLI ASİSTAN (SİNYAL ÜRETİCİ) ---
        akilli_sinyaller = []
        
        # 1. Aşırı Alım / Satım Uyarısı (RSI bazlı)
        if rsi >= 75:
            akilli_sinyaller.append("🚨 Kritik Uyarı: RSI 75 seviyesini aştı. Hissede aşırı alım var, kâr satışları (düzeltme) gelebilir.")
        elif rsi <= 25:
            akilli_sinyaller.append("💡 Fırsat Sinyali: RSI 25 seviyesinin altına indi. Aşırı satım bölgesinde, tepki alımları başlayabilir.")
            
        # 2. Trend Kırılımı Uyarısı (Hareketli Ortalama Kesişimi)
        # Sadece son güne değil, bir önceki güne de bakarak "yeni" bir kesişim var mı anlıyoruz
        onceki_gun = veri.iloc[-2].fillna(0)
        onceki_sma_20 = onceki_gun['SMA_20']
        onceki_sma_50 = onceki_gun['SMA_50']
        
        if onceki_sma_20 <= onceki_sma_50 and sma_20 > sma_50:
            akilli_sinyaller.append("🚀 Golden Cross Sinyali: 20 günlük ortalama, 50 günlük ortalamayı yukarı kesti. Güçlü bir yükseliş trendi başlıyor olabilir!")
        elif onceki_sma_20 >= onceki_sma_50 and sma_20 < sma_50:
            akilli_sinyaller.append("⚠️ Death Cross Sinyali: 20 günlük ortalama, 50 günlük ortalamayı aşağı kesti. Düşüş trendi derinleşebilir.")

        # 3. Hacim Patlaması Uyarısı
        # Son gün hacmi, 10 günlük ortalama hacmin 2 katından fazlaysa bu önemli bir harekettir
        if isinstance(ortalama_hacim, (int, float)) and gunluk_hacim > (ortalama_hacim * 2):
             akilli_sinyaller.append("📈 Olağandışı Hacim: Hissede son gün ortalamanın çok üzerinde bir hacim oluştu. Büyük oyuncular harekete geçmiş olabilir.")
        return {
            "sembol": hisse_kodu.upper(),
            "sirket_adi": sirket_adi,
            "fiyat": round(anlik_fiyat, 2),
            "temel_gostergeler": {
                "fk_orani": fk_orani,
                "kar_marji": kar_marji,
                "gunluk_hacim": gunluk_hacim,
                "ortalama_hacim": ortalama_hacim
            },
            "teknik_gostergeler": {
                "rsi_14": round(rsi, 2),
                "sma_20": round(sma_20, 2),
                "sma_50": round(sma_50, 2),
                "trend": trend_durumu
            },
            "grafik_verisi": {
                "fiyatlar": gecmis_fiyatlar,
                "tarihler": tarihler
            },
            "haberler": haber_listesi,
            # Artık yapay_zeka_analizi yerine algoritmik_analiz gönderiyoruz
            "yapay_zeka_analizi": algoritmik_yorum,
            "akilli_sinyaller": akilli_sinyaller # YENİ EKLENEN SATIR 
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Sunucu hatası: {str(e)}")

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