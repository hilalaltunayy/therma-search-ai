<div align="center">

<img src="assets/readme/hero.svg" width="100%" alt="Therma Search AI — termal İHA görüntülerinde derin öğrenmeyle insan tespiti">

<a href="README.md"><img src="https://img.shields.io/badge/T%C3%BCrk%C3%A7e-aktif-22D3EE?style=for-the-badge&labelColor=0B1426" alt="Türkçe (aktif)"></a>&nbsp;<a href="README.en.md"><img src="https://img.shields.io/badge/English-switch-C9B5F7?style=for-the-badge&labelColor=0B1426" alt="Switch to English"></a>

<br>

![Python](https://img.shields.io/badge/Python-3.10+-A8D9FA?style=flat-square&logo=python&logoColor=A8D9FA&labelColor=16243A) ![YOLO11s](https://img.shields.io/badge/YOLO11s-baseline-F6D58E?style=flat-square&logo=ultralytics&logoColor=F6D58E&labelColor=16243A) ![Next.js](https://img.shields.io/badge/Next.js-App_Router-C9B5F7?style=flat-square&logo=nextdotjs&logoColor=C9B5F7&labelColor=16243A) ![TypeScript](https://img.shields.io/badge/TypeScript-strict-A8D9FA?style=flat-square&logo=typescript&logoColor=A8D9FA&labelColor=16243A) ![Tailwind](https://img.shields.io/badge/Tailwind_CSS-v4-C9B5F7?style=flat-square&logo=tailwindcss&logoColor=C9B5F7&labelColor=16243A) ![Colab](https://img.shields.io/badge/Google_Colab-notebooks-F6D58E?style=flat-square&logo=googlecolab&logoColor=F6D58E&labelColor=16243A) ![Durum](https://img.shields.io/badge/aray%C3%BCz-DEMO_%2F_MOCK-F6D58E?style=flat-square&labelColor=16243A)

</div>

<br>

## ◉ Proje hakkında

Termal İHA görüntülerinde derin öğrenmeyle insan tespiti için bilgisayar mühendisliği bitirme projesi. Uzun vadede afet sonrası bölgesel arama-kurtarma önceliklendirmesi, haritalama ve erişilebilir rota önerilerine temel oluşturacaktır.

> [!NOTE]
> **Faz 1 teslimi:** Modüler Python altyapısı ve HIT-UAV keşif araçları. Bu teslimde henüz eğitim, model ağırlığı, model metriği veya gerçek veri seti ölçümü yoktu. YOLO11s ile başlanması, ardından RF-DETR Small karşılaştırılması planlandı.
>
> **Güncel durum:** YOLO11s eğitimi (Notebook 04), WiSARD dış değerlendirmesi (Notebook 05) ve hata analizi (Notebook 06) eklendi; Faz 07 kontrollü eğitim hazırlığı aşamasında. RF-DETR Small karşılaştırması hâlâ planlı. Ayrıntılar aşağıdaki [notebook fazlarında](#-notebook-fazları). Tek görüntü için senkron FastAPI servisi ve frontend HTTP entegrasyonu da uygulanmıştır; gerçek `best.pt` ile uçtan uca test henüz yapılmamıştır.

<img src="assets/readme/pipeline-tr.svg" width="100%" alt="İşleyiş: termal İHA görüntüsü → derin öğrenme tespiti → arama-kurtarma önceliklendirme">

<div align="center">

| 🚀 Başla | 💻 Ürün | 🧪 Araştırma | 📚 Referans |
| :---: | :---: | :---: | :---: |
| [Başlangıç](#-başlangıç) | [Arayüz](#-arayüz) | [Notebook fazları](#-notebook-fazları) | [Bağımlılıklar](#-bağımlılıklar) |
| [Web uygulaması](#-web-uygulaması-faz-2-web) | [Gerçek ve mock](#gerçek-ve-mock) | [Yol haritası](#-yol-haritası) | [Doğrulama ve sınırlar](#-doğrulama-ve-sınırlar) |
| [Dosya ağacı](#-dosya-ağacı) | [Backend ve API](#-backend-ve-api) | | [Codex ve Claude Code](#-codex-ve-claude-code) |

</div>

## 💻 Arayüz

**Mevcut arayüz** — backend bağlı değilken DEMO / MOCK modunda.

<table>
  <tr>
    <td width="50%"><img src="assets/readme/screenshots/01-detection-workspace.webp" alt="Detection Workspace — dosya yükleme alanı ve analiz görevi paneli"><br><sub><b>Detection Workspace</b> · dosya yükleme, analiz görevi, güven eşiği</sub></td>
    <td width="50%"><img src="assets/readme/screenshots/02-detection-analytics.webp" alt="Detection Analytics — analiz sonucu yokken boş durum"><br><sub><b>Detection Analytics</b> · gerçek veri olmadan örnek değer gösterilmez</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="assets/readme/screenshots/03-search-rescue.webp" alt="Search & Rescue — planlı modül kartları"><br><sub><b>Search &amp; Rescue</b> · ikinci dönem modülleri, "Planlı · veri yok"</sub></td>
    <td width="50%"><img src="assets/readme/screenshots/04-model-dataset-lab.webp" alt="Model & Dataset Lab — planlı mühendislik kartları"><br><sub><b>Model &amp; Dataset Lab</b> · beklenen kaynak raporlarını listeler</sub></td>
  </tr>
</table>

> [!IMPORTANT]
> Aşağıdaki iki görsel **hedef tasarım / konsepttir**: model ve backend bağlandığında arayüzün nasıl görüneceğini gösterir. Görsellerdeki tespitler, skorlar ve "API bağlı / Model yüklendi" durumu gerçek bir çalıştırmanın çıktısı değildir.

<table>
  <tr>
    <td width="50%"><img src="assets/readme/screenshots/05-concept-workspace.webp" alt="Konsept: termal görüntüde iki kişi tespiti"><br><sub><b>Konsept</b> · termal görüntüde Person kutuları</sub></td>
    <td width="50%"><img src="assets/readme/screenshots/06-concept-analytics.webp" alt="Konsept: analiz özeti, skor dağılımı ve geçmiş"><br><sub><b>Konsept</b> · analiz özeti, skor dağılımı, geçmiş</sub></td>
  </tr>
</table>

## 🧭 Yol haritası

<img src="assets/readme/roadmap-tr.svg" width="100%" alt="Yol haritası: Notebook 01–06 ve web arayüzü tamamlandı, Faz 07 devam ediyor; RF-DETR, FastAPI bağlantısı ve arama-kurtarma modülleri planlı">

> [!NOTE]
> Yol haritası görseli PR #14 aşamasını korur. FastAPI bağlantısının güncel uygulama ve doğrulama durumu [Backend ve API](#-backend-ve-api) bölümündedir.

## 🚀 Başlangıç

Python **3.10+** ve CPU yeterlidir. Proje kökünde:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-test.txt
python -m unittest discover -s tests -v
python tests/validate_notebook.py
```

> [!TIP]
> Windows etkinleştirme komutu: `.venv\Scripts\activate`. Notebook doğrulayıcı küçük sentetik veriler üretir; veri seti veya model indirmez. Çıktıları Git'e alınmayan `outputs/validation/` altına yazar.

## 🌐 Web uygulaması (Faz 2, `web/`)

Therma Search AI operasyon arayüzü: Next.js (App Router) + React + TypeScript (strict) + Tailwind CSS v4. Python projesinden bağımsızdır; Node.js **20.9+** gerekir.

```bash
cd web
npm ci
npm run dev        # http://localhost:3000  (Detection Workspace'e yönlenir)
```

Üretim denemesi ve kontroller:

```bash
npm run build && npm run start   # üretim derlemesi
npm run lint
npm run typecheck
npm test                         # vitest birim testleri
```

> [!WARNING]
> **Mod ayrımı:** Varsayılan `mock` modunda tarayıcı içi **DEMO / MOCK DATA** servisi çalışır: yüklediğiniz dosya gerçekten önizlenir/oynatılır, ancak kutular ve skorlar **yapay, tohumlu rastgele** değerlerdir ve görüntü içeriğiyle ilgisi yoktur; süreler simülasyondur. Mock modunda dosyalar hiçbir yere gönderilmez. `NEXT_PUBLIC_THERMA_API_MODE=http` (`web/.env.example`) tek JPEG/PNG için uygulanan senkron FastAPI servisini kullanır; güvenilen yerel Person YOLO11s checkpoint'i gerekir. Fake modelle HTTP entegrasyon testleri geçti; **gerçek `best.pt` ile uçtan uca test henüz yapılmadı**. HTTP hatasında mock'a geçilmez; video/job simülasyonu yalnız DEMO modundadır.

### Gerçek ve mock

Aşağıdaki tablo PR #14 görsellerindeki varsayılan DEMO kapsamını korur. HTTP modunda model çıkarımı, kutular, skorlar, ölçülmüş süre ve health/capabilities artık servis tarafından sağlanır; kalıcı geçmiş/GPS/rota hâlâ planlıdır. Gerçek checkpoint ile uçtan uca doğrulama beklenmektedir.

| ✅ Gerçek (çalışır) | 🧪 Mock / henüz yok |
| --- | --- |
| Dosya seçme/sürükleme, tür-boyut doğrulaması, görüntü/video önizleme ve oynatma | Tespit kutuları ve skorlar (yapay) |
| Eşik filtresi, kutu/etiket/sınıf anahtarları, orijinal/işlenmiş/bölünmüş görünüm | Model çıkarımı, işlem süresi (simülasyon) |
| İş durumu akışı: hazır, işleniyor, başarılı, hata, iptal (hata mock'ta simüle edilir) | GPS, risk puanı, harita, rota, ekipler ve Model & Dataset Lab (yalnızca "Planlı" kartları) |
| İstatistik/histogram/zaman çizelgesi hesapları (verilen sonuç üzerinden) | Kalıcı analiz geçmişi, backend sağlık/yetenek bilgisi |

DEMO modundaki MP4 oynatma tarayıcının H.264 desteğine bağlıdır; çözülemeyen dosya açık hata mesajıyla reddedilir. Eski taslak bağlantısı: [docs/api-contract.md](docs/api-contract.md) artık [tek kanonik sözleşmeye](docs/inference_api_contract.md) yönlendirir. Tasarım sistemi: [docs/frontend-design-system.md](docs/frontend-design-system.md).

## 🔌 Backend ve API

| Özellik | İlk gerçek sürüm |
| --- | --- |
| Tek görüntü | Senkron `POST /api/v1/detections`; multipart `image`, isteğe bağlı `confidence=0.25` |
| Sağlık / yetenekler | `GET /api/v1/health`, `GET /api/v1/capabilities` |
| Doğrulama | JPEG/PNG, en fazla **10 MiB / 25 milyon piksel**; EXIF yönü uygulanır |
| Çıktı | Person=0, yönlendirilmiş orijinal piksel `bbox_xyxy`; gerçek checkpoint SHA256/sürüm ve ölçülmüş işlem süresi |
| Sınırlar | Video/asenkron job endpoint'i yok; model/veri indirme veya eğitim başlatılmaz |

> [!IMPORTANT]
> Otomatik doğrulamalar **fake model** kullanır. Gerçek `best.pt` checkpoint'i ile uçtan uca test henüz yapılmadı; model accuracy/latency başarısı iddia edilmez. Mevcut araştırma metrikleri ayrı deneylerin sonuçlarıdır.

Güvenilen yerel `best.pt` dosyasını Git dışındaki `weights/best.pt` konumuna önceden kopyalayın. Etkin Python ortamında, proje kökünden:

```bash
python -m pip install -r requirements-inference.txt
export THERMA_CHECKPOINT="$PWD/weights/best.pt"
export THERMA_DEVICE=cpu
export THERMA_CORS_ORIGINS=http://localhost:3000
uvicorn src.api.app:create_app --factory --host 127.0.0.1 --port 8000 --workers 1
```

Swagger: **http://localhost:8000/docs**. Örnek istek:

```bash
curl --fail-with-body http://localhost:8000/api/v1/detections \
  -F 'image=@/absolute/path/thermal.png;type=image/png' \
  -F 'confidence=0.25'
```

`web/.env.local` içine aşağıdakileri yazıp Next.js'i yeniden başlatın (`cd web && npm ci && npm run dev`):

```dotenv
NEXT_PUBLIC_THERMA_API_MODE=http
NEXT_PUBLIC_THERMA_API_URL=http://localhost:8000
```

[📘 Kurulum · Windows/CUDA · gerçek checkpoint ile kontrol](docs/inference_service.md) · [🔗 Kanonik sözleşme](docs/inference_api_contract.md) · [✅ Çalıştırılmış doğrulamalar](docs/validation_inference_service.md)

Python/web kontrolleri ve `python tests/run_api_web_integration.py` fake-model canlı HTTP testleri için çalıştırılır. Model ağırlıkları kullanıcıdan HTTP üzerinden alınmaz, Git'e eklenmez; eski checkpoint/veri/raporlar korunur. Docker ve ONNX ayrı sonraki aşamalardır.

## 🌳 Dosya ağacı

<img src="assets/readme/structure-tr.svg" width="100%" alt="Depo yapısı şeması: Python çekirdeği (src/data, src/training, src/evaluation), araştırma akışı (notebooks, configs, tests), ürün ve doküman (web, docs, kök dosyalar)">

<details>
<summary><b>Metin olarak tam dosya ağacı</b> (kopyalamak için)</summary>

```text
therma-search-ai/
├── README.md · README.en.md
├── AGENTS.md · CLAUDE.md
├── requirements.txt
├── requirements-colab.txt
├── requirements-training-colab.txt
├── requirements-api.txt · requirements-inference.txt · requirements-test.txt
├── .gitignore
├── .github/workflows/readme-change-audit.yml
├── .github/workflows/inference-tests.yml
├── assets/readme/                 # README görselleri
├── web/                           # Faz 2 web uygulaması (Next.js)
│   └── src/ app · components · features · lib · state · config
├── configs/
│   ├── hit_uav.example.json
│   └── phase07_experiment_matrix.json
├── docs/
│   ├── api-contract.md · inference_api_contract.md
│   ├── inference_service.md · validation_inference_service.md
│   ├── frontend-design-system.md
│   ├── dataset_sources.md · research_decisions.md
│   ├── leakage_review.md · wisard_exploration.md
│   ├── yolo11s_baseline.md · wisard_external_evaluation.md
│   ├── phase06_error_analysis.md · phase06_evidence_review.md
│   ├── phase07_controlled_training.md · phase07_experiment_matrix.md
│   └── validation*.md             # doğrulama kayıtları
├── notebooks/
│   ├── 01_hit_uav_exploration.ipynb
│   ├── 02_hit_uav_real_audit.ipynb
│   ├── 03_wisard_exploration.ipynb
│   ├── 04_hit_uav_yolo_training.ipynb
│   ├── 05_wisard_external_evaluation.ipynb
│   ├── 06_hit_uav_error_analysis.ipynb
│   └── 07_hit_uav_controlled_training.ipynb
├── src/
│   ├── __init__.py
│   ├── api/                       # FastAPI: app.py · images.py · schemas.py
│   ├── data/
│   │   ├── inventory.py · annotations.py · audit.py
│   │   ├── download.py · exploration.py
│   │   ├── hit_uav.py · hit_uav_archive.py · hit_uav_reports.py
│   │   ├── leakage.py · leakage_reports.py
│   │   └── wisard.py · wisard_reports.py · wisard_sample*.py
│   ├── training/
│   │   ├── baseline.py · hit_uav_yolo.py
│   │   └── phase07_plan.py · phase07_runtime.py
│   └── evaluation/
│       ├── inference.py · person_detection.py · native_preflight.py
│       ├── error_analysis.py · phase06*.py
│       └── wisard_external*.py
└── tests/
    ├── test_*.py                  # unittest
    └── validate_*.py              # notebook doğrulayıcıları
```

</details>

`data/`, `outputs/`, `.venv/`, büyük görüntü/arşivler ve model ağırlıkları yok sayılır. Commit öncesi `git status --short` ile dosyaları ayrıca kontrol edin.

<sub>Faz 1 tesliminde `training/` ve `evaluation/` yalnızca yer tutucuydu; sonraki fazlarda yukarıdaki modüller eklendi.</sub>

## 🧪 Notebook fazları

| Faz | Notebook | Ne yapar | Çalışma zamanı | Aç |
| :---: | --- | --- | :---: | :---: |
| **01** | `01_hit_uav_exploration` | HIT-UAV keşfi: dosya ağacı, ham etiketler, sayım ve kalite | CPU | [Kurulum ↓](#01--colabda-notebooku-çalıştırma) |
| **02** | `02_hit_uav_real_audit` | Drive ZIP'inden gerçek veri denetimi, etiketsiz görüntüler, sızıntı denetimi | CPU | [![Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/hilalaltunayy/therma-search-ai/blob/feature/hit-uav-leakage-review/notebooks/02_hit_uav_real_audit.ipynb) |
| **03** | `03_wisard_exploration` | WiSARD IR/VIS örneği: bütünlük, eşleştirme hipotezleri, benzerlik | CPU | [![Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/hilalaltunayy/therma-search-ai/blob/main/notebooks/03_wisard_exploration.ipynb) |
| **04** | `04_hit_uav_yolo_training` | Person-only YOLO11s eğitimi ve ayrı test | GPU | [![Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/hilalaltunayy/therma-search-ai/blob/main/notebooks/04_hit_uav_yolo_training.ipynb) |
| **05** | `05_wisard_external_evaluation` | WiSARD IR zero-shot dış değerlendirme | GPU (tercihen) | [![Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/hilalaltunayy/therma-search-ai/blob/main/notebooks/05_wisard_external_evaluation.ipynb) |
| **06** | `06_hit_uav_error_analysis` | Validation hata analizi ve kontrollü deney planı | GPU (tercihen) | [![Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/hilalaltunayy/therma-search-ai/blob/main/notebooks/06_hit_uav_error_analysis.ipynb) |
| **07** | `07_hit_uav_controlled_training` | Kontrollü eğitim hazırlığı ve GPU bellek preflight; eğitim kapısı kapalı | GPU | [Notebook ↗](notebooks/07_hit_uav_controlled_training.ipynb) |

Her fazın tam açıklaması aşağıda; başlığa tıklayarak açın.

<details>
<summary><b>01 · Colab'da notebook'u çalıştırma</b></summary>

<a id="01--colabda-notebooku-çalıştırma"></a>

1. `notebooks/01_hit_uav_exploration.ipynb` dosyasını Colab'a yükleyin veya kendi GitHub deponuzdan açın. CPU çalışma zamanı seçin.
2. **Proje kodunun tamamını** `/content/therma-search-ai` içine yükleyin veya kendi depo URL'nizle klonlayın. Notebook'u tek başına yüklemek `src/` modüllerini sağlamaz. Bu işlem veri setini sağlamaz.
3. Bir kurulum hücresinde `%pip install -r /content/therma-search-ai/requirements.txt` çalıştırın. Gerekirse notebook'taki `PROJECT_ROOT` yolunu ayarlayın.
4. Önce resmî Zenodo **v1.2.1** kaydının sabit ID'sini ve kullanım koşullarını doğrulayın. Metadata bölümünde `RECORD_ID` ve `CHECK_REMOTE_METADATA` ayarlayın. Bu bölüm yalnızca metadata alır.
5. Mevcut, bütünlüğü doğrulanmış veriyi Drive'dan bağlayıp `DATA_ROOT` seçin. Gelecekte indirmeye karar verirseniz notebook'taki **ayrı ve varsayılan kapalı** indirme/çıkarma bölümlerini kullanın; dosya adı ve boyut limitleri kullanıcı tarafından girilir.
6. Dosya ağacı ve ham etiketleri inceleyin. `configs/hit_uav.example.json` kopyasını gerçek şema, koordinat konvansiyonu ve mevcut split yollarıyla doldurun; `CONFIG_PATH` yolunu bu kopyaya yöneltin. `schema_confirmed` ancak bu incelemeden sonra `true` yapılmalıdır. Örnek config gerçek veri yolları içermez.
7. Sayım, kutu gösterimi ve kalite hücrelerini çalıştırın. `HASH_IMAGES=True` tam dosya kopyası kontrolünü açar. İsterseniz `SAVE_REPORT=True` ile raporu kaydedin. Boş veya hatalı veri ölçülmüş gibi sunulmaz.

Ayrıntılı kaynak/sürüm durumu ve WiSARD küçük örnek seçeneği: [docs/dataset_sources.md](docs/dataset_sources.md). Koordinat, sınıf sayımı ve metodoloji kararları: [docs/research_decisions.md](docs/research_decisions.md).

</details>

<details>
<summary><b>02 · Drive arşiviyle otomatik gerçek veri denetimi</b></summary>

<br>

[02_hit_uav_real_audit.ipynb](notebooks/02_hit_uav_real_audit.ipynb) mevcut ZIP'i **indirmeden ve tamamen çıkarmadan** okur. Kullanıcının Colab'da doğruladığı `annotation`, `filename`, piksel `xywh` ve 0–4 sınıf eşlemesi için ayrı HIT-UAV adaptörü kullanır. Notebook 01 ve genel COCO/VOC okuyucuları korunmuştur.

1. [Notebook 02'yi Colab'da açın](https://colab.research.google.com/github/hilalaltunayy/therma-search-ai/blob/feature/hit-uav-leakage-review/notebooks/02_hit_uav_real_audit.ipynb) ve CPU çalışma zamanında hücreleri sırayla çalıştırın. Kod revizyonu notebook içinde sabitlenir; rapora gerçek commit yazılır.
2. İlk hücre public kod deposunu hazırlar ve yalnızca `requirements-colab.txt` paketlerini `--no-deps` ile kontrol eder. **Ana requirements.txt'yi Colab'da kurmayın:** bu hafif yol ipykernel/jupyter-client paketlerini değiştirmez; mevcut Pillow 11.3.0 ve Matplotlib 3.10.0 aralıklarla uyumludur.
3. Drive bağlantısına izin verin. Varsayılan arşiv: `/content/drive/MyDrive/ThermaSearchAI/datasets/hit_uav_v1.2.1.zip`. Yolunuz aynıysa ek ayar gerekmez. Mevcut ZIP bulunamazsa indirme yerine açık hata verilir.
4. Kalıcı çıktılar `/content/drive/MyDrive/ThermaSearchAI/reports/hit_uav/run_.../` içine otomatik kaydedilir: sınıf ve Person boyut grafikleri, varsayılan üç kutulu örnek PNG, split CSV'si, kalite JSON'u ve sürüm/tarih/commit/yapılandırma metadata'sı. Önceki raporlar korunur; tüm görüntüler yeniden kaydedilmez.

Önceki kullanıcı sayımları train **2029/8533/17628**, val **290/1168/2460**, test **579/2611/4811** (görüntü/Person/nesne) yalnızca karşılaştırma referansıdır. Notebook bunları yeniden hesaplar, uyuşmazlığı gösterir. Yaklaşık 12×19 medyanı sonuca kopyalanmaz. DontCare korunur. Ortak dosya adı kontrolü yakın kare/aynı uçuş sızıntısını kanıtlamaz veya dışlamaz; splitler değişmez.

Bu geliştirme ortamında gerçek Drive arşivi erişilebilir değildir; yeni akış sentetik ZIP ile sınanmıştır. Kullanıcının önceki MD5 doğrulaması metadata'da **kullanıcı beyanı** olarak saklanır; bu çalıştırmada yeniden MD5 hesaplandığı iddia edilmez. Okunan üyelerde ZIP CRC denetlenir. Raporlama ve kapsam ayrıntıları notebook'tadır.

</details>

<details>
<summary><b>02 · Etiketsiz görüntüler ve sızıntı denetimi (bölüm 9–11)</b></summary>

<br>

Notebook 02'nin sonuna **9–11. bölümler** eklendi; Notebook 01 değişmedi. Güncel notebook'u açıp ilk kurulum/Drive/ZIP hücreleriyle mevcut analizi çalıştırın; ardından **9 · yapılandırma**, **10 · tarama/kayıt**, **11 · görsel inceleme** hücrelerini sırayla çalıştırın. Yeni bölümler `src/data/leakage.py` ve `leakage_reports.py` modüllerini kullanır; bootstrap kod referansı bu modülleri içeren sürüme sabitlenir. Yeni notebook'u temiz Colab CPU çalışma zamanında açın.

Sıfır **ham** anotasyonlu görüntüler seçilir; kullanıcının bildirdiği 21/3/8 sayıları yeniden hesaplanıp karşılaştırılır. Her splitin tüm contact sheet sayfaları gösterilir; dosya adları ve `review_id` ile eşleşen `manual_review.csv` dosyasında insan varlığını elle değerlendirin. İnsan kararı alanları boş bırakılır; otomatik negatif kabulü veya etiket değişikliği yapılmaz. DontCare anotasyon sayılır. Hatalı kutudan dolayı boş kalan veya görüntü kaydı eksik olan örnekler ayrı gerekçeyle işaretlenir.

Kaynak ZIP'teki görüntü dosya baytları ve ayrıca doğal mod/boyut/pikseller için SHA256 hesaplanır. **Tam kopya örtüşmeleri**, 64 bit dHash **Hamming ≤4** yakınlık adaylarından ayrı raporlanır. Eşik ve çıktı limitleri 9. bölümde ayarlanır. Tekdüze termal sahneler yanlış benzerlik üretebilir; görsel benzerlik kesin sızıntı değildir. Dosya adı grupları doğrulanmamış hipotezdir; uçuş kimliği değildir. Yakın uçuş karelerini kaçırma olasılığı devam eder.

Yeni paket aynı Drive kökünde `run_leakage_.../` dizinine kaydedilir: contact sheet PNG'leri, manuel CSV, hash envanteri, exact çift CSV/tüm grup JSON'u, near aday CSV'si, en fazla 12 çift görseli, dosya adı hipotezleri ve kapsam/hata/limit/kaynak bilgili özet JSON. Eski raporlar ve kullanıcı kararları korunur. Tüm split-dışı okunabilir çiftler taranır; CSV sınırına ulaşılırsa toplam ve kesilme durumu açıkça kaydedilir. Ayrıntılar: [docs/leakage_review.md](docs/leakage_review.md).

</details>

<details>
<summary><b>03 · WiSARD: Tümünü çalıştır</b></summary>

<br>

[Notebook 03’ü Colab’da açın](https://colab.research.google.com/github/hilalaltunayy/therma-search-ai/blob/main/notebooks/03_wisard_exploration.ipynb), CPU çalışma zamanında **Çalışma zamanı → Tümünü çalıştır** seçin. İlk Drive bağlantısında Google erişim izni gerekebilir. Hücre, regex, PairingSpec/LabelSpec veya kare numarası girmeniz gerekmez.

Varsayılan mevcut ZIP: `/content/drive/MyDrive/ThermaSearchAI/datasets/WiSARD_Multi_Modal_Sample.zip`. Notebook bilinen MtErie IR/VIS örneğinde bütün görüntü/etiketleri yeniden sayar; bütünlük, sınıflar, boş/eksik etiketler, kutu boyutları, count.txt, iki eşleştirme hipotezi ve modalite içi dHash/SHA benzerliği denetimini çalıştırır. Her hipotezden yeterli aday varsa 10 farklı kare ground-truth kutularıyla kaydedilir. Yeni run klasöründeki CSV/JSON, 200 DPI PNG ve akademik Markdown raporu otomatik olarak `/content/drive/MyDrive/ThermaSearchAI/reports/wisard/run_wisard_.../` altına yazılır. Önceki raporlar korunur.

IR n ↔ VIS n ve IR n ↔ VIS n−1 ayrı raporlanır. Tercih **geçici hipotezdir**; sayı uyumu/EXIF saat adayı fiziksel senkronizasyonu kesinleştirmez. İnsan anotasyonu benzersiz kişi sayısı değildir; IR/VIS sayımları ayrı tutulur. Boş TXT otomatik negatif kabul edilmez. Bilinmeyen ZIP’te etiket/eşleştirme tahmini yapılmadan açık tanılama raporu üretilir. ZIP yoksa indirilmez; hata kaydı yazılır. Eğitim ve rastgele split oluşturulmaz.

Notebook 01/02, HIT-UAV analizleri, veri dosyaları ve eski raporlar korunur. Gerçek WiSARD ZIP’i geliştirme ortamında erişilebilir değildir; doğrulama sentetik fixture ve notebook yürütmesiyle yapılır. [Yöntem ve çıktıların ayrıntıları](docs/wisard_exploration.md) · [Yeni doğrulama kaydı](docs/validation_wisard_one_pass.md).

</details>

<details>
<summary><b>04 · İlk YOLO11s eğitimi</b></summary>

<br>

[Notebook 04’ü Colab’da açın](https://colab.research.google.com/github/hilalaltunayy/therma-search-ai/blob/main/notebooks/04_hit_uav_yolo_training.ipynb), **GPU** çalışma zamanı seçip **Tümünü çalıştır** deyin. İlk Drive bağlantı izni gerekebilir. Mevcut `ThermaSearchAI/datasets/hit_uav_v1.2.1.zip` otomatik okunur; veri doğrulanır, Person-only YOLO kopyası hazırlanır, 40 epoch/patience 10 ile YOLO11s eğitilir ve validation ile seçilen `best.pt` ayrı test edilir. GPU yoksa CPU eğitimi başlamaz. Gereken pretrained ağırlık Colab’da indirilir; model/veri sonuçları bu geliştirme tesliminde üretilmiş değildir.

Güvenli başlangıç politikası: sıfır **ham** anotasyonlu ve DontCare içeren görüntüler bütün splitlerden türetilmiş kopyada dışlanır; diğer sınıf kutuları hedef dışı arka plandır. Dışlanan görüntü/Person sayıları ve kalan Person-arka plan örnekleri ayrı raporlanır. Kaynak veriler ve özgün split üyelikleri korunur. Veri/dönüşüm hatası varsa eğitim başlamaz. Sonuçlar filtrelenmiş test alt kümesindeki **exploratory baseline**’dır; bildirilen 1880 dHash adayı nedeniyle bağımsız saha genellemesi iddia edilmez.

Çıktılar `ThermaSearchAI/runs/hit_uav_yolo11s/run_yolo11s_.../` altında Drive’a kaydedilir: best.pt, manifest, train/validation loss/metrikleri, ayrı test mAP ve sabit eşikte Precision/Recall, PR eğrileri, confusion matrix, GT/prediction ve FP/FN örnekleri, süre/GPU/sürüm/parametreler. Ağırlıklar GitHub’a gönderilmez. Notebook 01–03 ve frontend dosyaları değiştirilmez.

[Çalıştırma, veri politikası ve bilimsel kapsam](docs/yolo11s_baseline.md) · [FastAPI/Next.js ortak inference sözleşmesi](docs/inference_api_contract.md) · [Doğrulama kaydı](docs/validation_yolo11s_baseline.md). Eğitim bağımlılığı ayrı `requirements-training-colab.txt` içindedir.

</details>

<details>
<summary><b>05 · WiSARD IR zero-shot dış değerlendirme</b></summary>

<br>

[Notebook 05’i Colab’da açın](https://colab.research.google.com/github/hilalaltunayy/therma-search-ai/blob/main/notebooks/05_wisard_external_evaluation.ipynb), tercihen GPU seçip **Çalışma zamanı → Tümünü çalıştır** deyin. İlk Drive izni gerekebilir. Notebook, `run_yolo11s_20261120T151540Z_78fb2af9/best.pt` ve mevcut WiSARD örnek ZIP’ini otomatik kullanır; model/veri indirmez, yeniden eğitim yapmaz.

Yalnızca doğrulanmış IR görüntüleri değerlendirilir. Boş TXT dosyalı belirsiz görüntüler skor dışında bırakılır ve görsel inceleme için kaydedilir. Bozuk IR anotasyonu bütün skorlamayı durdurur. Ultralytics mAP ile sabit confidence=.25 / IoU=.50 TP-FP-FN sonuçları ayrı hesaplanır; küçük nesne recall’u açık GT paydaları kullanır. Eşik optimizasyonu, VIS, eşleştirme ve senkronizasyon yoktur.

Model/ZIP SHA256, sürümler, cihaz, yapılandırma, per-image CSV/JSONL, 200 DPI görseller ve raporlar `ThermaSearchAI/reports/wisard_external_eval/run_wisard_external_.../` altına otomatik kaydedilir. GPU yoksa CPU değerlendirmesi mümkündür. Bu tek uçuşlu, zamansal ilişkili örnek sınırlı bir çapraz veri seti stres testidir; bağımsız görev genellemesi kanıtı değildir ve HIT-UAV skorlarıyla doğrudan eşdeğer benchmark sayılmaz.

[Protokol ve çalıştırma ayrıntıları](docs/wisard_external_evaluation.md) · [Gerçekte çalıştırılan doğrulamalar](docs/validation_wisard_external.md). Önceki notebook’lar, model run’ları, raporlar ve frontend korunur.

</details>

<details>
<summary><b>06 · Kaynak validation hata analizi ve kontrollü deney planı</b></summary>

<br>

[Notebook 06’yı Colab’da açın](https://colab.research.google.com/github/hilalaltunayy/therma-search-ai/blob/main/notebooks/06_hit_uav_error_analysis.ipynb), tercihen GPU seçip **Tümünü çalıştır** deyin. Mevcut HIT-UAV checkpoint’i yalnızca özgün filtered validation üzerinde incelenir; eğitim, test inference veya WiSARD model seçimi yapılmaz. Önceki DontCare/sıfır-ham-anotasyon politikası korunur. WiSARD ZIP’i varsa yalnızca GT/piksel betimlemesi yapılır.

Yeni hata kategorileri, küçük nesne recall’u, confidence/kontrast/boyut dağılımları, native/fixed yöntem denetimi ve raporlar `ThermaSearchAI/reports/phase06_error_analysis/run_phase06_.../` altına kaydedilir. [Çalıştırma ve yöntem](docs/phase06_error_analysis.md) · [Ek paket incelemesi](docs/phase06_evidence_review.md) · [Çalıştırılmamış Faz 07 deney matrisi](docs/phase07_experiment_matrix.md). WiSARD artık görülmüş tanılama verisidir; final genelleme için yeni bağımsız dış veri gerekir.

</details>

<details>
<summary><b>07 · Kontrollü eğitim hazırlığı</b></summary>

<br>

Faz 07 kontrollü eğitim hazırlığı: [Notebook 07](notebooks/07_hit_uav_controlled_training.ipynb) ve [gerçek baseline ayarları/Colab talimatları](docs/phase07_controlled_training.md). Varsayılan Tümünü çalıştır hazırlık + GPU bellek preflight yapar; eğitim kapısı kapalıdır.

</details>

## 📦 Bağımlılıklar

<div align="center">

![Pillow](https://img.shields.io/badge/Pillow-g%C3%B6r%C3%BCnt%C3%BC-A8D9FA?style=flat-square&labelColor=16243A) ![Matplotlib](https://img.shields.io/badge/Matplotlib-grafik-C9B5F7?style=flat-square&labelColor=16243A) ![nbformat](https://img.shields.io/badge/nbformat-notebook-F6D58E?style=flat-square&labelColor=16243A) ![nbclient](https://img.shields.io/badge/nbclient-y%C3%BCr%C3%BCtme-A8D9FA?style=flat-square&labelColor=16243A) ![ipykernel](https://img.shields.io/badge/ipykernel-%C3%A7ekirdek-C9B5F7?style=flat-square&labelColor=16243A)

</div>

| Doğrudan bağımlılık | Kullanım |
| --- | --- |
| Pillow | Görüntü çözünürlüğü, piksel yükleme ve bütünlük kontrolü |
| Matplotlib | Sınıf/çözünürlük dağılımı ve kutulu örnekler |
| nbformat | Notebook üretimi ve şema doğrulama |
| nbclient | Hücreleri baştan sona çalıştırma |
| ipykernel | Python notebook çekirdeği |

Testler standart `unittest` kullanır; pytest gerekmez. Aralıklar requirements.txt içindedir; tam ortam kilidi değildir. Her keşif raporu kullanılan sürümleri kaydeder. Eğitim bağımlılıkları `requirements-training-colab.txt`, servis `requirements-inference.txt`, fake-model dahil bütün Python testleri `requirements-test.txt` içindedir; API bağımlılıkları ayrı `requirements-api.txt` dosyasındadır.

## ✅ Doğrulama ve sınırlar

Gerçekten çalıştırılan kontroller ve sonuçları [docs/validation.md](docs/validation.md) içinde kayıtlıdır. Sentetik testler gerçek HIT-UAV doğrulaması değildir.

<details>
<summary><b>Faz 1 teslimine ait sınırlar ve sonraki adım</b></summary>

<br>

İlk Faz 1 tesliminde Zenodo ve WiSARD proje sitesine bu Cloud ortamından erişim politikayla engellendi. Bu nedenle Zenodo v1.2.1 kayıt ID'si/lisansı/checksum'ları ve WiSARD dağıtım sürümü/örnek bağlantısı henüz doğrulanamadı. Görüntü sayıları, çözünürlükler, DontCare ayrıntıları, gerçek etiket şeması ve split üyelikleri yerel veri üzerinde henüz ölçülmedi. Genel COCO/VOC adaptörlerinin gerçek dağıtımla uyumu da doğrulanmayı bekliyor.

**Bir sonraki adım:** Notebook 02 ile mevcut Drive arşivindeki sayımları yeniden üretmek ve kalıcı kalite raporlarını incelemek; lisans/sızıntı incelemesini ayrıca tamamlamak. Eğitimden önce DontCare ve sızıntı/değerlendirme protokolü için kullanıcı onayı alınacaktır.

</details>

## 🤖 Codex ve Claude Code

[AGENTS.md](AGENTS.md) ortak kuralların tek ana kaynağıdır. Codex bu dosyayı proje talimatı olarak kullanır. [CLAUDE.md](CLAUDE.md) ilk satırdaki `@AGENTS.md` ile aynı kuralları Claude Code'a aktarır; ardından yalnızca Claude Code'a özgü kısa kullanım notları bulunur. Ortak kuralları değiştirirken AGENTS.md güncellenir; iki dosyada kopya kurallar tutulmaz. Claude API, MCP, hook veya otomasyon kurulmadı.

<br>

<img src="assets/readme/footer.svg" width="100%" alt="">

<div align="center"><sub><a href="#">↑ Başa dön</a> · <a href="README.en.md">English</a></sub></div>
