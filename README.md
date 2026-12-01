# 📺 Smart TV Performance Analyzer

Gömülü Linux çalıştıran Smart TV'lerin bellek ve sistem performansını seri port üzerinden ölçen, senaryolara göre analiz eden ve iki yazılım sürümü arasındaki farkları raporlayan bir test aracı.

Bir Smart TV üreticisindeki stajım sırasında, yeni yazılım sürümlerinde bellek kullanımının artıp artmadığını hızlıca görebilmek için geliştirdim. Şirkete ait tüm veriler, loglar ve cihaza özel ifadeler bu repodan çıkarıldı; repodaki örnek veriler tamamen sentetiktir.

## 🎯 Özellikler

- ✅ **Seri port üzerinden veri toplama:** TV'ye USB-seri dönüştürücüyle bağlanır, `/proc/meminfo`, `/proc/loadavg` ve `/proc/[pid]/status` dosyalarından düzenli aralıklarla ölçüm alır
- ✅ **Senaryo bazlı testler:** Boşta bekleme, ana ekran, tarayıcı, video oynatma ve video sonrası aşamalarını yönlendirmeli şekilde çalıştırır
- ✅ **Uzun süreli film testi:** Seri logdaki olaylardan filmin başladığını ve bittiğini otomatik algılar, saatlerce sürebilen testlerde belirli aralıklarla snapshot alır
- ✅ **Proses bazlı analiz:** Hangi servisin ne kadar bellek kullandığını (RSS) ve video oynatma sırasında nasıl değiştiğini gösterir
- ✅ **Bellek toparlanma kontrolü:** Video kapatıldıktan sonra belleğin başlangıç seviyesine dönüp dönmediğini tolerans değerine göre değerlendirir
- ✅ **Sürüm karşılaştırma:** İki test koşusunu senaryo senaryo karşılaştırarak olası bellek regresyonlarını bulur
- ✅ **Veri kalitesi puanı:** Eksik ölçüm, aykırı değer ve tutarsızlıkları puanlayarak testin güvenilirliğini gösterir
- ✅ **Raporlama:** CSV özetleri, grafikler ve tek sayfalık HTML rapor üretir
- ✅ **Masaüstü arayüzü:** Testi başlatma/durdurma, canlı seri log, TV terminali, geçmiş testlerin trend analizi, uyarı merkezi ve karşılaştırma ekranları

## 📸 Örnek Çıktılar

Aşağıdaki grafikler `data/sample/` içindeki sentetik verilerden üretildi.

**Senaryolara göre RAM kullanımı**

![RAM kullanımı](docs/sample-report/performance_ram_timeline.png)

**İki yazılım sürümünün karşılaştırması**

![Sürüm karşılaştırması](docs/sample-report/comparison/comparison_average_ram.png)

Örnek HTML rapor: [`docs/sample-report/smart_tv_performance_report.html`](docs/sample-report/smart_tv_performance_report.html)

## 🛠️ Teknik Detaylar

- **Seri iletişim:** TV'nin seri konsoluna bağlanılır, her ölçümde tek satırlık bir kabuk komutu gönderilir ve çıktı düzenli ifadelerle (regex) ayrıştırılır. Komut çıktısı TV'nin kendi log akışıyla karıştığı için her ölçüm satırı sabit bir önekle (`PERFCSV,`) başlar ve yalnızca bu satırlar ayrıştırılır.
- **Güvenli durdurma:** Arayüzden durdurulan test, TV'de çalışan komutu kesip o ana kadar toplanan veriyi kaydederek kapanır.
- **Gizli komutlar:** Tarayıcıyı açan cihaza özel komut ekranda gösterilmez ve dosyaya yazılmaz; yalnızca o test boyunca bellekte tutulur.
- **Analiz:** pandas ile senaryo bazında ortalama, en yüksek ve en düşük değerler, video sırasındaki değişim ve toparlanma oranı hesaplanır; matplotlib ile grafikler çizilir.

## 📁 Proje Yapısı

```
scripts/
├── tv_analyzer.py            # Tek giriş noktası (CLI)
├── test_runner.py            # Seri port üzerinden test koşusu
├── analyze.py                # Senaryo bazlı sistem RAM analizi
├── process_analyze.py        # Proses bazlı RSS analizi
├── memory_detail_analyze.py  # Ayrıntılı /proc/meminfo analizi
├── movie_analyze.py          # Uzun süreli film testi analizi ve raporu
├── compare_tests.py          # İki test koşusunun karşılaştırması
├── quality_check.py          # Veri kalitesi puanı
├── generate_report.py        # HTML rapor
├── import_log.py             # Ham seri logdan CSV üretme
├── system_check.py           # Kurulum ve bağımlılık kontrolü
├── generate_sample_data.py   # Sentetik örnek veri üretimi
└── gui.py                    # Tkinter masaüstü arayüzü
```

## 🚀 Çalıştırma

### TV'ye bağlanmadan, örnek veriyle

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

.venv/bin/python scripts/generate_sample_data.py

.venv/bin/python scripts/tv_analyzer.py all \
  --system-input data/sample/all_scenarios.csv \
  --process-input data/sample/process_snapshots.csv \
  --detail-input data/sample/memory_detail.csv

.venv/bin/python scripts/tv_analyzer.py compare \
  --baseline data/sample/all_scenarios.csv \
  --current data/sample/all_scenarios_new_build.csv
```

Raporlar `reports/` klasörüne yazılır.

### Gerçek bir TV ile (Linux)

```bash
./setup.sh      # sistem paketleri ve Python ortamı
./run_gui.sh    # arayüzü açar
```

Ya da komut satırından:

```bash
.venv/bin/python scripts/tv_analyzer.py run-test --port /dev/ttyUSB0
```

Film testinde başlangıç ve bitiş olaylarını algılamak için TV'nin seri loguna yazdığı olay metinleri `TV_MOVIE_PLAYING_KEYWORD` ve `TV_MOVIE_STOPPED_KEYWORD` ortam değişkenleriyle ayarlanabilir.

## 🧰 Teknolojiler

Python · pandas · NumPy · matplotlib · Tkinter · Embedded Linux (`/proc`) · Seri haberleşme (UART)
