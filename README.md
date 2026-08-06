# Aday Eşleştirme Motoru

Kriterlere göre aday adaylarını normalize eden, tekilleştiren, ağırlıklı olarak
puanlayan ve sıralayan bir motor.

> **Bu projede bağlı bir veri sağlayıcısı yoktur.** Motor tarafı tamamen
> çalışır durumdadır; aday verisinin nereden geleceği teknik değil hukuki bir
> karardır ve bilinçli olarak kuruma bırakılmıştır. Gerekçe, hukuki analiz ve
> alternatifler için **[RAPOR.md](RAPOR.md)**.

## Ne yapar

```
kriterler → [kaynak] → normalize → tekilleştir → skorla → sırala → ekran
                ↑
         bağlanmamış giriş noktası
```

- **Normalize** — ünvan kısaltmalarını açar (`Sr. SWE` → `senior software engineer`),
  yetenek yazımlarını kanonikleştirir (`reactjs`/`React.js` → `React`, `k8s` → `Kubernetes`),
  lokasyonu şehir/ülkeye ayırır, iş geçmişi tarihlerinden tecrübe yılını hesaplar
  (çakışan dönemleri üst üste saymaz).
- **Tekilleştirme** — aynı kişinin birden fazla kaydını birleştirir; kimlik anahtarı
  yoksa isim+şirket benzerliğine bakar, zengin kayıt kazanır.
- **Skorlama** — 0–100 ağırlıklı puan **ve puanın kriter bazlı gerekçesi**.
  Kırılımın toplamı skora birebir eşittir; arayüzde olduğu gibi gösterilir.
- **Saklama yok** — veritabanı yoktur. Sonuçlar yalnızca sunucu belleğinde,
  TTL süresince tutulur. Diske hiçbir kişisel veri yazılmaz.

## Kurulum

```bash
python -m venv .venv
```

```bash
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

```bash
copy .env.example .env
```

## Çalıştırma

```bash
.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

- Arayüz: <http://127.0.0.1:8000>
- API dokümanı: <http://127.0.0.1:8000/docs>

## Veri bağlama

Motor çalışması için aday kayıtlarına ihtiyaç duyar. Kayıtları hukuken nasıl elde
ettiğiniz sizin kararınızdır (bkz. [RAPOR.md](RAPOR.md)); bu repo hiçbir yere
bağlanmaz.

**1. Dosya bırakın** — JSON, JSONL veya CSV:

```json
[
  {
    "id": "1",
    "fullName": "Ad Soyad",
    "positions": [
      { "title": "Senior Java Developer", "companyName": "Şirket", "startDate": "2017-01-01" }
    ],
    "location": "Istanbul, Türkiye",
    "skills": ["Java", "Spring Boot"]
  }
]
```

**2. `.env` içinde yolu gösterin:**

```
SOURCE_FILE=data/candidates.json
```

**3. Alan adları farklıysa** `config/mapping.yaml` düzenleyin — Python koduna
dokunmanız gerekmez:

```yaml
full_name:
  - fullName
  - firstName + lastName      # birleştirme
current_title:
  - positions[0].title        # liste indeksi
  - jobTitle
```

Her alan için aday yol listesi verilir, ilk **dolu** olan kazanır.

## Yeni bir kaynak yazmak

Dosya yerine bir API'ye bağlanacaksanız `CandidateSource` arayüzünü uygulamak
yeterlidir; motorda tek satır değişmez.

```python
class MySource(CandidateSource):
    @property
    def capabilities(self) -> SourceCapabilities:
        return SourceCapabilities(name="my-source", description="...")

    async def search(self, criteria) -> AsyncIterator[RawCandidate]:
        for row in ...:
            yield RawCandidate(payload=row, source="my-source")
```

Sonra `app/sources/registry.py` içindeki `_BUILDERS` sözlüğüne ekleyin.

HTTP tabanlı bir kaynak yazacaksanız `app/transport/ratelimit.py` hazırdır:
token bucket, jitter'lı exponential backoff, `Retry-After` desteği ve
yeniden deneme sarmalayıcısı içerir.

## Testler

```bash
.venv\Scripts\python.exe -m pytest -q
```

61 test: alan eşleme, normalize (tarih/tecrübe/kanonikleştirme), tekilleştirme,
skorlama (kırılım toplamı = skor, eleme, takma ad eşleşmesi), boru hattı
uçtan uca, bellek deposu TTL, ve hız sınırlama altyapısı.

## Proje yapısı

| Yol | İş |
|---|---|
| `app/sources/base.py` | `CandidateSource` arayüzü — **bağlanmamış giriş noktası** |
| `app/sources/file_source.py` | Nötr dosya girişi (JSON/JSONL/CSV) |
| `app/sources/mapping.py` | `config/mapping.yaml` tabanlı alan eşleme |
| `app/processing/normalize.py` | Ünvan/yetenek/lokasyon/tecrübe temizliği |
| `app/processing/dedup.py` | Tekilleştirme ve birleştirme |
| `app/matching/scorer.py` | Ağırlıklı skorlama + gerekçe kırılımı |
| `app/transport/ratelimit.py` | HTTP kaynakları için hazır altyapı (kullanılmıyor) |
| `app/store.py` | TTL'li bellek içi sonuç deposu (kalıcı değil) |
| `app/pipeline.py` | Orkestrasyon |
| `app/api.py` / `app/web.py` | JSON API / HTML arayüz |
