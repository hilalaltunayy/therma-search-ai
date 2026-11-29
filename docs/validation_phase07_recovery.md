# Faz 07 kurtarma — gerçekten çalıştırılan kontroller

29 Kasım 2026, CPU geliştirme ortamı. **Gerçek GPU eğitimi, A2 resume ve yeni model değerlendirmesi çalıştırılmadı.**

```bash
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python tests/validate_phase07_notebook.py
.venv/bin/python -m compileall -q src tests
git diff --check
```

- Tüm Python suite: **168 test geçti**, 58.829 saniye; mevcut 144 test korunur, kurtarma için 24 yeni sentetik test eklenir.
- Notebook 07, üstten alta CPU yürütme: `read_only_default`, `trusted_cpu_empty`, `missing_block` **3/3 geçti**. Bootstrap/Drive yerine sentetik dizin ve yerel kod kullanılır. Eğitim/GPU preflight/lock arşivi/storage migration kapıları kapalıdır. Kaynak blok ve lock hash'leri önce/sonra eşittir.
- Notebook 01–07: nbformat şema doğrulaması ve IPython dönüşümünden sonra her kod hücresinin Python derlemesi geçti. Bu, Notebook 01–06'nın gerçek veriyle veya baştan sona yeniden çalıştırıldığı anlamına gelmez.
- `compileall` ve diff whitespace kontrolü geçti. `web/` değişmedi; web testleri bu Python kurtarma değişikliği için yeniden çalıştırılmadı.

Yeni testler: ENOSPC, bağlantı kesilmesi/yarım nesne, eksik dosya, bozuk hash/marker, exact-byte dedup ve no-overwrite, read-only tüm-blok envanter, onay/değişen lock/süreç engeli, immutable plan migration, CPU checkpoint sözleşmesi/optimizer/history, eski snapshot hash'ine bağlı genel yerel checkpoint, yayımlanmamış local bundle, teknik doğrulama hatasını “checkpoint yok” saymama, A2 restart onayı, sertifikalı epoch 2 resume ve history/stopper aktarımı, A2→R1 sırası ve C0/A1 koruması, native save upload hatası ve native final_eval strip işleminin yalnız yeni kopyayı etkilemesi. Hiçbir sentetik model/metric gerçek performans değildir.

## Kod sabitlemesi

Notebook 07 `CODE_REF`: **6938d838b287aeabb42b136592d5c48a2c2acbc6**. Bu ilk commit kurtarma modüllerini ve 24 testi içerir; notebook/docs takip commit'inde sabitlenir. GitHub'dan alınan commit ayrı temiz worktree'de açılarak 24 kurtarma testi ayrıca geçti (3.844 saniye). Bu commit içeriğiyle çalışma ağacındaki aşağıdaki dosyaların bayt eşitliği de doğrulandı:

| Dosya | SHA256 |
|---|---|
| `src/training/checkpoint_store.py` | `db01fe279b31b11885680e306eb93de0724b73b02bc066b3c1d13b6fe9ae6f54` |
| `src/training/phase07_recovery.py` | `a099e6b4f9112be8c65a4ee2e573731a0ba2cd19c21f70bbf3cbe95e38e74a02` |
| `src/training/phase07_durable.py` | `035b1049ebc74ebe6e714c188423d393db5276903744a1dc31065d44c35b7ddd` |
| `tests/test_phase07_recovery.py` | `1cd8244168444ecc31f9e71a25698bb60ed1dbcca367c4dc75b7b64ac3531b29` |

Eski frozen deneyin Git/plan kimliği yeniden yazılmaz. Storage geçişi hem eski hem yeni Git revizyonunu açıkça kaydeder.

## Gerçek dosya kanıtı ve erişim sınırı

Drive metadata envanteri: iki blok, 166 klasör, 615 dosya. Seçili küçük JSON/CSV/lock kayıtları yalnız okunarak incelendi. C0 son `best.pt` salt okunur kopyası: 19.165.978 bayt, SHA256 `7b6718fdaddec8d807b65cbdd82f485d728db3786b1220d60371f153e9d49d7b`, kayıtla eşleşti ve ZIP CRC geçti. Torch deserialize/inference yapılmadı. Gerçek ağırlık/veri/denetim çıktıları commit edilmez.

Metadata envanteri, tüm uzak checkpoint'lerin bayt SHA doğrulaması olarak sunulmaz. A1 tamamlanan son attempt'te `.pt` bulunmaması ve A2 Drive'da 0 `.pt`/erişilen CSV'de 12 epoch, kullanıcı beyanındaki tamamlanma/15 epoch bilgisinden ayrı kaydedilir. Canlı Colab `/content` ve RAM burada erişilebilir değildir. [Kurtarma rehberindeki bulgular ve hücre adımları](phase07_checkpoint_recovery.md) esas alınmalıdır.
