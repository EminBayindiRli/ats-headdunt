# Aday Kaynak Bulma Aracı — Durum Raporu

**Tarih:** 6 Ağustos 2026
**Konu:** Headhunt ekibi için kriter bazlı aday eşleştirme aracı — teknik durum,
veri kaynağı analizi ve karar önerileri

---

## 1. Yönetici özeti

İstenen aracın **teknik olarak zor olan tüm kısmı tamamlandı ve çalışır durumda**:
kriter girişi, veri normalizasyonu, aynı kişinin tekilleştirilmesi, ağırlıklı
skorlama, gerekçeli sıralama ve arayüz. 61 otomatik test ile doğrulanmıştır.

**Veri kaynağı bilinçli olarak bağlanmamıştır.** Bunun sebebi teknik yetersizlik
değil, hukuki risktir: aday verisini nereden aldığımız, aracın kendisinden çok
daha ağır sonuçlar doğuran bir karardır ve kurumun hukuk/veri koruma birimini
ilgilendirir.

Araç, veri kaynağı takılabilir bir mimariyle yazılmıştır. Kurum hangi yolu
seçerse seçsin, **tek bir adaptör sınıfı yazılarak** bağlanır; motorun geri
kalanında hiçbir değişiklik gerekmez.

**Karar beklenen konu:** Bölüm 5'teki dört veri kaynağı seçeneğinden hangisiyle
ilerleneceği.

---

## 2. İstenen iş

Headhunt ekibi hâlihazırda LinkedIn üzerinden elle aday tarıyor. Talep:
belirli kriterler (pozisyon, yetenekler, tecrübe, lokasyon) girilince uygun
adayları getiren, puanlayıp sıralayan bir araç.

Bu, mevcut ATS'ten bağımsız yeni bir çalışmadır.

---

## 3. Yapılanlar

### 3.1 Eşleştirme motoru (tamamlandı)

```
kriterler → [veri kaynağı] → normalize → tekilleştir → skorla → sırala → ekran
                   ↑
            bağlanmamış giriş noktası
```

**Normalizasyon.** Farklı kaynaklardan gelen veri hiçbir zaman aynı formatta
değildir. Motor şunları yapar:

- Ünvan kısaltmalarını açar: `Sr. SWE` → `senior software engineer`
- Yetenek yazımlarını tekilleştirir: `reactjs`, `React.js`, `React` → tek kayıt;
  `k8s` → `Kubernetes`
- Lokasyonu şehir/ülke olarak ayrıştırır, uzaktan çalışma ifadelerini tanır
- İş geçmişi tarihlerinden toplam tecrübeyi hesaplar — **çakışan dönemleri üst
  üste saymaz** (aynı anda iki pozisyonda görünen adaylar şişirilmiş tecrübe
  göstermez)

**Tekilleştirme.** Aynı kişi birden fazla kayıtla gelebilir. Motor önce kimlik
anahtarına, o yoksa isim + şirket benzerliğine bakar; eşleşen kayıtları
birleştirir ve **daha dolu olan kaydı esas alır**, eksik alanları diğerinden
tamamlar.

**Skorlama.** Her aday 0–100 arası puan alır. Ağırlıklar:

| Kriter | Ağırlık |
|---|---|
| Pozisyon eşleşmesi | 25 |
| Zorunlu yetenekler | 40 |
| Tercih edilen yetenekler | 15 |
| Tecrübe aralığı | 12 |
| Lokasyon | 8 |

Kritik özellik: **puanın neden o kadar olduğu kriter kriter kaydedilir ve
arayüzde gösterilir.** Örnek bir aday detayı:

| Kriter | Kazanılan | Gerekçe |
|---|---|---|
| Pozisyon | 25.0 / 25 | 'Senior Java Developer' ~ aranan (benzerlik %100) |
| Zorunlu yetenekler | 40.0 / 40 | 2/2 eşleşti |
| Tercih edilen yetenekler | 7.5 / 15 | 1/2 eşleşti — Kubernetes |
| Tecrübe | 12.0 / 12 | 9.6 yıl — aralık içinde |
| Lokasyon | 8.0 / 8 | 'Istanbul, Türkiye' (benzerlik %100) |
| **Toplam** | **92.5** | |

Bu, aracı "kara kutu" olmaktan çıkarır: işe alım uzmanı neden bu adayın üstte
olduğunu görebilir, ağırlıkları tartışabilir.

Ayrıca "zorunlu yeteneği eksik olanı ele" seçeneği ile katı filtreleme yapılabilir.

### 3.2 Veri koruma tasarımı

- **Veritabanı yoktur.** Sonuçlar yalnızca sunucu belleğinde, süreli olarak
  tutulur; süre dolunca veya sunucu kapanınca silinir.
- **Diske hiçbir kişisel veri yazılmaz.** Bu, otomatik testle de doğrulanır
  (`test_nothing_is_written_to_disk`).
- Saklama olmadığı için saklama süresi, VERBİS kaydı ve silme altyapısı
  yükümlülüklerinin büyük kısmı doğmaz.

### 3.3 Bağlantı altyapısı (hazır, kullanılmıyor)

İleride bir API'ye bağlanılacaksa gereken ve en çok hata yapılan altyapı
önceden yazılmıştır: hız sınırlama (token bucket), `Retry-After` desteği,
jitter'lı exponential backoff, yeniden deneme sarmalayıcısı. Bunlar test
edilmiştir ancak hiçbir adrese bağlanmaz.

### 3.4 Doğrulama

61 otomatik test geçmektedir: alan eşleme, normalizasyon (tarih ayrıştırma,
çakışan dönem birleştirme, kanonikleştirme), tekilleştirme, skorlama (kırılım
toplamının skora eşitliği, eleme, takma ad eşleşmesi), boru hattı uçtan uca,
bellek deposu süre yönetimi ve hız sınırlama.

---

## 4. Veri kaynağı neden bağlanmadı

Konu üç ayrı hukuki katmandan oluşur ve bunlar sık karıştırılır.

### Katman 1 — Aracı hizmet sağlayıcı kullanmak

Apify, Bright Data gibi platformlardan hizmet almak başlı başına yasaldır.
Bunlar faturalı, kurumsal hizmet veren şirketlerdir. **Ancak bu, çekilen
verinin hukukiliğini kendiliğinden sağlamaz.**

### Katman 2 — LinkedIn'den veri çekilmesi

Bu platformlardaki LinkedIn araçlarının çoğu üçüncü taraf geliştiricilere aittir
ve yaptıkları iş yine scraping'dir; aracı kullanmak scraping'i ortadan
kaldırmaz, yalnızca bizden bir adım uzağa taşır.

Hukuki durum net değildir. ABD'de *hiQ v. LinkedIn* davasında herkese açık veriyi
toplamanın bilgisayar suçu sayılmadığına hükmedilmiş, ancak dava 2022'de hiQ'nun
kullanım koşulları ihlalini kabul etmesi ve kalıcı tedbir kararıyla sonuçlanmıştır.
LinkedIn bu konuda ihtarname göndermekte ve dava açmaktadır.

### Katman 3 — Verinin bizim tarafımızdan işlenmesi (asıl mesele)

**Aday verisini işlediğimiz anda KVKK anlamında "veri sorumlusu" biz oluruz.**
Hizmet sağlayıcı en fazla "veri işleyen" konumundadır. Yani aracı kullanmak bizi
korumaz. Doğan yükümlülükler:

- **Hukuki sebep.** İşe alım için genellikle "meşru menfaat" (KVKK m.5/2-f)
  dayanağı ileri sürülür; savunulabilir ancak otomatik değildir, gerekçelendirilmesi
  gerekir.
- **Aydınlatma yükümlülüğü (KVKK m.10 / GDPR m.14).** Veriyi kişinin kendisinden
  almadığımız için, ilgili kişiyi makul sürede (GDPR'da en geç 1 ay) veya ilk
  iletişimde bilgilendirmek zorunluluğu doğar. **Sektördeki benzer araçların
  büyük kısmı bu maddeyi karşılamamaktadır.**
- **İlgili kişi hakları.** Erişim, düzeltme, silme ve işlemeye itiraz taleplerini
  karşılayacak bir süreç gerekir.
- **VERBİS kaydı ve etki değerlendirmesi**, hacim ve otomatik değerlendirme
  durumuna göre gündeme gelebilir.

Emsal olarak Clearview AI, yalnızca herkese açık kaynaklardan topladığı veriler
nedeniyle Avrupa'da birden çok ülkede idari para cezasına çarptırılmıştır.
"Herkese açık" olmak, "serbestçe işlenebilir" anlamına gelmemektedir.

### Sonuç

Bu üç katmanın değerlendirilmesi mühendislik kararı değildir. Kurumun veri
koruma sorumlusu ve hukuk biriminin görüşü olmadan bir kaynağa bağlanmak,
riski görünmez biçimde şirkete aktarmak olurdu. Bu nedenle motor tamamlanmış,
bağlantı noktası açık bırakılmıştır.

---

## 5. Veri kaynağı alternatifleri

### Seçenek A — LinkedIn resmi API'si (Talent Solutions / RSC)

**Önemli bulgu: Resmi API istenen işlevi sağlamamaktadır.**

LinkedIn'in genel amaçlı bir "kriterlere göre kişi ara" API'si yoktur. Bu yetenek
yalnızca kısıtlı partner programları içinde bulunur ve şu koşullara tabidir:

- Yalnızca tüzel kişiler başvurabilir (adesso başvurabilir)
- Onay süreci 3–6 ay, kabul oranı %10'un altında
- İmzalı API sözleşmesi ve veri kullanım kısıtlamaları

Daha kritik olan şudur: onay alınsa bile **Recruiter System Connect, aday arama
yeteneği vermez.** Yaptığı iş, ATS ile müşterinin mevcut LinkedIn Recruiter
lisansı arasında veri senkronizasyonudur. Arama, LinkedIn Recruiter'ın kendi
arayüzünde yapılmaya devam eder — çünkü LinkedIn'in sattığı ürün tam olarak
odur. Bu yeteneğin API'ye açılması kendi ürünlerini ikame edeceğinden, öngörülebilir
gelecekte açılması beklenmemektedir.

| | |
|---|---|
| İstenen işlevi karşılar mı | **Hayır** |
| Hukuki durum | Temiz |
| Süre | 3–6 ay (ve sonuç yine yetersiz) |

### Seçenek B — Lisanslı üçüncü taraf sağlayıcı

Apify, Bright Data, Proxycurl gibi sağlayıcılar kriter bazlı profil verisi sunar.

| | |
|---|---|
| İstenen işlevi karşılar mı | **Evet** |
| Hukuki durum | **Tartışmalı** — Bölüm 4'teki üç katmanın tamamı geçerli |
| Süre | Gün mertebesinde |
| Maliyet | Kredi/abonelik bazlı, deneme kotaları mevcut |

Seçilmesi hâlinde gerekenler: hukuk/DPO onayı, aydınlatma süreci kurgusu,
işleme envanterine kayıt, sağlayıcı sözleşmesinin veri işleyen sıfatıyla
incelenmesi.

### Seçenek C — LinkedIn Recruiter lisansı + dışa aktarım

Ekip zaten Recruiter lisansı kullanıyorsa, arama LinkedIn arayüzünde yapılır;
sonuç listesi dışa aktarılıp araca verilir.

| | |
|---|---|
| İstenen işlevi karşılar mı | **Kısmen** — arama elle, puanlama/sıralama otomatik |
| Hukuki durum | **Temiz** — veri lisanslı üründen, kendi koşulları içinde alınır |
| Süre | Lisans varsa hemen |

Bu seçenekte araç, "aday bulma" yerine "bulunan adayları objektif kriterlerle
puanlayıp sıralama" işini üstlenir. Ekibin asıl zaman kaybı zaten uzun listeleri
elle elemekte olduğundan, pratik faydanın önemli kısmı korunur.

### Seçenek D — Aday onaylı akış (Sign In with LinkedIn)

Aday, kuruma ait bir sayfada kendi LinkedIn hesabıyla giriş yaparak profilini
paylaşır.

| | |
|---|---|
| İstenen işlevi karşılar mı | **Hayır** — yalnızca kuruma başvuran adaylar için |
| Hukuki durum | **Tamamen temiz** — açık rıza mevcut |
| Süre | Hemen |

Headhunt (giden) akışını karşılamaz, ancak gelen aday havuzu için en güvenli
yöntemdir ve diğer seçeneklerle birlikte kullanılabilir.

---

## 6. Öneri

**Kısa vadede Seçenek C (Recruiter dışa aktarımı) ile başlanması önerilir.**

Gerekçe: hukuken temizdir, ek maliyet doğurmaz (lisans zaten varsa), hemen
uygulanabilir ve aracın sağladığı asıl faydayı — uzun listelerin objektif,
gerekçeli biçimde puanlanıp sıralanmasını — bugün devreye alır. Ekibin en çok
zaman kaybettiği adım budur.

**Seçenek B, ancak hukuk/DPO onayı alınırsa değerlendirilmelidir.** Teknik
tarafı hazırdır; eksik olan tek şey kurumsal onaydır. Onay çıkarsa bağlantı
kısa sürede tamamlanır.

**Seçenek A'nın istenen işlevi sağlamadığı** dikkate alınmalı, bu yönde süreç
başlatılarak zaman kaybedilmemelidir.

---

## 7. Karar beklenen konular

1. Hangi veri kaynağı seçeneğiyle ilerlenecek?
2. Seçenek B düşünülüyorsa, veri koruma sorumlusu görüşü ne zaman alınabilir?
3. Recruiter lisansı ve dışa aktarım yetkisi mevcut mu? (Seçenek C için)
4. Aydınlatma yükümlülüğü hangi süreçle karşılanacak? (B veya C seçilirse)
5. Skorlama ağırlıkları (Bölüm 3.1) ekibin önceliklerine uygun mu?

---

## 8. Teknik ek — kaynak nasıl bağlanır

Karar verildiğinde yapılacak iş tek bir sınıf yazmaktır:

```python
class YeniKaynak(CandidateSource):
    @property
    def capabilities(self) -> SourceCapabilities:
        return SourceCapabilities(name="yeni-kaynak", description="...")

    async def search(self, criteria) -> AsyncIterator[RawCandidate]:
        for kayit in ...:
            yield RawCandidate(payload=kayit, source="yeni-kaynak")
```

Ardından `app/sources/registry.py` içine kaydedilir. Alan adları farklıysa
`config/mapping.yaml` düzenlenir — kod değişikliği gerekmez. Motorun geri
kalanında hiçbir değişiklik yapılmaz.

HTTP tabanlı bir kaynak için hız sınırlama, yeniden deneme ve `Retry-After`
altyapısı `app/transport/ratelimit.py` içinde hazır beklemektedir.

Dosya tabanlı giriş (Seçenek C için yeterlidir) hâlihazırda çalışmaktadır:
JSON, JSONL veya CSV dosyası bırakmak ve `.env` içinde yolunu göstermek yeterlidir.
