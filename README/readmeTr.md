<p align="center">
  <img width="256" height="256" src="../branding/wropasi.png" />
  <h1 align="center">wropasi (Wrong Package Silly!)</h1>
</p>
<p align="center">
  <img src="https://img.shields.io/github/license/Reend21/wropasi">
</p>

> wropasi şu anda alfa aşamasındadır. Yani kararlı sürüm için hâlâ gidilecek uzun bir yol var. Katkılarınız memnuniyetle karşılanır.

wropasi, modern ve kullanıcı dostu Linux dağıtımlarındaki paket yönetimiyle ilgili bir UX (kullanıcı deneyimi) sorununu çözen yardımcı bir yazılımdır.

## Bu yazılım tam olarak ne işe yarıyor?

Şöyle açıklayayım: Standart bir Linux dağıtımında, paket yöneticinizle uyumlu olmayan bir paketi (örneğin Linux Mint üzerinde bir `.rpm` dosyasını) indirip kurmaya çalıştığınızda; masaüstü ortamınıza bağlı uygulama seçim penceresi açılır ya da doğrudan arşiv yöneticiniz başlatılır.

Bu durum yeni bir Linux kullanıcısı için kafa karıştırıcı olabilir, çünkü Windows veya macOS'te genellikle tek bir paket yönetim sistemiyle çalışırsınız. Linux'ta ise çok sayıda paket yöneticisi ve paket formatı bulunduğundan bu bir UX sorunu oluşturur. wropasi, işte bu sorunu çözmeyi hedefler.

## wropasi bu sorunu nasıl çözüyor?

wropasi, soruna 2 basit yöntemle yaklaşır: **Kullanıcıyı Bilgilendirmek** ve **Kullanıcıya Rehberlik Etmek**.

### Kullanıcıyı Bilgilendirmek
Öncelikle kullanıcıya, açmaya çalıştığı paketin sistemiyle uyumlu olmadığını bildirmek isteriz. wropasi, bunu anlaşılır ve hoş bir metin ile sembolik bir görsel içeren bir Adwaita penceresiyle yapar. Artık kullanıcı, sisteminin mevcut paketi kuramayacağını bilir. Ancak herhangi bir **Rehberlik** olmadan bu durum, kullanıcıyı yarı yolda bırakmak anlamına gelir.

### Kullanıcıya Rehberlik Etmek
Bilgilendirmenin ardından, kullanıcının yerel paket yöneticisine ve kurmaya çalıştığı paket formatına göre çeşitli seçenekler sunulur: paketi dağıtım depolarında aramak, Flatpak veya Snap üzerinde aramak, `alien` aracıyla `.deb` ve `.rpm` formatlarına dönüştürmek ve diğer paket yöneticileri için benzer yöntemler. Bu sayede kullanıcı hem bilgilendirilmiş hem de ne yapacağını öğrenmiş olur.

## Ekran Görüntüleri

<img src="../showcase.gif" alt="tanıtım gif" width="1366" height="768"/>

## Desteklenen Paket Yöneticileri
wropasi'nin desteklediği paket yöneticileri şunlardır:

- **Debian** tabanlı paket yöneticileri (DPKG/APT/DEB)
- **openSUSE** tabanlı paket yöneticisi (ZYPPER/RPM)
- **Fedora** tabanlı paket yöneticisi (DNF/RPM)
- **Arch Linux** tabanlı paket yöneticileri (PACMAN/.pkg.tar.*/PKGBUILD)
- **Void Linux** tabanlı paket yöneticisi (XBPS/.xbps)
- **Alpine Linux** tabanlı paket yöneticisi (APK/.apk)
- **Flatpak** (`.flatpak` / `.flatpakref`)
- **AppImage** (`.AppImage`)
- **Snap** (`.snap`)
- **Solus ve Pisi Linux** tabanlı paket yöneticileri (EOPKG/PISI)

## Geliştirme

wropasi şu anda **alfa** aşamasındadır; yani uygulama çalışıyor ancak **yerelleştirme entegrasyonunu tamamlamam**, **hem Türkçe hem de İngilizce tüm dizeleri düzgünce kontrol etmem** ve **uygulamayı `.deb` ile `.rpm` olarak paketlemem** gerekiyor. Ondan sonra kararlı bir sürümden bahsedebiliriz.

Katkıda bulunmak ister misin? Harikasın! Bunun için [Katkı Rehberi](../CONTRIBUTE.md) dosyasına göz atabilirsin.

Bir sorun mu buldun? Kendin düzeltebiliyorsan düzgün bir pull request açabilirsin. Düzeltemiyorsan bir issue oluşturman yeterli.

### Test ve Yerel Kurulum

#### Ön Koşullar
Önce şunların kurulu olduğundan emin olun:
- Python 3.10+
- GTK 4 ve Libadwaita
- PyGObject
- `xdg-utils` (`xdg-mime`)

#### Test İçin Yerel Kurulum
Gerçek masaüstü ve dosya yöneticisi entegrasyonunu test etmek için `wropasi`'yi `~/.local` altına kurabilirsiniz:

```bash
git clone https://github.com/Reend21/wropasi.git
cd wropasi
PYTHONPATH=app/src python3 -m wropasi --install
```

`~/.local/bin` dizininin `PATH` değişkeninizde olduğundan emin olun. Kurulumdan sonra dosya yöneticinizde desteklenen paket dosyalarını (`.deb`, `.rpm`, `.flatpak`, `.flatpakref`, `.snap`, `.AppImage`, `.pkg.tar.*`, `PKGBUILD`, `.pisi`, `.eopkg`, `.xbps`, `.apk`) çalıştırdığınızda `wropasi` açılacaktır; ya da terminalden şu şekilde çalıştırabilirsiniz:

```bash
wropasi /dosya/yolu/paket.deb
```

Ayrıca kontrol panelini açabilir, sistem tepsisinde başlatabilir veya tanılama çıktısı alabilirsiniz:

```bash
wropasi --dashboard
wropasi --tray
wropasi --diagnose
```

#### Test senaryolarını çalıştırma
Paket dosyası kurmadan veya oluşturmadan tüm arayüz pencerelerini ve uyumluluk durumlarını önizlemek için:

```bash
PYTHONPATH=app/src python3 -m wropasi --test list
PYTHONPATH=app/src python3 -m wropasi --test <senaryo-id>
```
*(wropasi zaten kuruluysa doğrudan `wropasi --test <senaryo-id>` komutunu kullanabilirsiniz.)*

#### Kaldırma
Yerel olarak kurulan tüm dosyaları, MIME ilişkilendirmelerini ve kullanıcı verilerini kaldırmak için:

```bash
wropasi --uninstall
```
*(Eğer `~/.local/bin` dizini `PATH` içinde değilse `PYTHONPATH=app/src python3 -m wropasi --uninstall` komutunu kullanabilirsiniz.)*

## Büyük Dil Modeli (Yapay Zeka) Kullanım Beyanı

Evet, bu proje için Büyük Dil Modelleri (yapay zeka) kullandım. İsterseniz bu projeye "ai slop" diyebilirsiniz. Ama önce, bu yazılımda hangi yapay zeka modellerini nerelerde kullandığımıza bakalım.

### Hangi yapay zeka modelleri kullanıldı?

Bu projede kullanılan yapay zeka modelleri:

- Gemini 3.8 Flash
- Gemini 4 Hydrogen
- Claude Sonnet & Opus 5.5
- Deepseek Flash V4.1

Bu projede kullanılan yapay zeka arayüzleri:

- Antigravity (agy)
- Opencode

### Projenin hangi kısımları yapay zeka modelleri tarafından oluşturuldu?

- Doğal olarak yazılımın kaynak kodu
- Proje dizin yapısı
- Yerelleştirme entegrasyonu (i18n)
- **po** ve **app** dizinlerindeki tüm dosyalar

### Projenin hangi kısımları yapay zeka modelleri tarafından oluşturulmadı?

- Yazılımın temel algoritması (Bilgilendir ve Rehberlik Et)
- Logo
- Bu README dosyası
- JavaScript prototipi
- Projedeki tüm metinler
- Türkçe ve İngilizce yerelleştirme
- Yazılımın `.rpm` ve `.deb` paketleri

İşte bu kadar.

## Lisans
Bu yazılım kesinlikle hiçbir garanti vermez.
wropasi, GPL-3.0 Lisansı ile lisanslanmıştır. Daha fazla bilgi için [LICENSE](../LICENSE) dosyasına bakınız.
