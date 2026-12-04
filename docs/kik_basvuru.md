# KİK'e veri erişim izni başvurusu (taslak): Kurul kararları + ihale dokümanları

Gönderim: CİMER (cimer.gov.tr) "Kamu İhale Kurumu" ya da KİK resmî e-posta / KEP adresi.
ÖNEMLİ: Bilgi edinme başvurusu OLARAK GÖNDERME. Bilgi Edinme Yönetmeliği m.42 erişilen bilginin ticari amaçla
kullanılmasını yasaklıyor; bu yolla alınan veri üründe kullanılamaz. Talep "veri paylaşımı / erişim izni" olmalı.

Neden (iç not, gönderilmez): EKAP v2'de Kurul kararları (2026-12-02) ve ihale arama / doküman indirme (2026-12-04,
`b_ihalearama/api/Ihale/GetListByParameters`, `EkapDokumanYonlendirme/GetDokumanUrl`) girişsiz görülebiliyor ama her
istek kısa ömürlü insan doğrulaması çerezine (`ekap.human-verification`, ~20 dk) bağlı. Programla aşmak YOK; yol izin.

Köşeli parantezli yerleri doldur. İki konu tek dilekçede; Kurum ayrı cevaplamak isterse 1. ve 2. talepler bağımsızdır.

---

**Kamu İhale Kurumu Başkanlığına**

**Konu:** Kamu İhale Kurulu kararlarına ve EKAP'ta yayımlanan ihale dokümanlarına program aracılığıyla erişim izni
talebi

Sayın Yetkili,

[Ad Soyad] olarak, kamu ihalelerine katılan firmalara yönelik bir karar destek yazılımı geliştiriyorum. Yazılım,
kullanıcının sorusunu mevzuat metinlerine ve Kurumunuzun yayımladığı verilere dayandırarak cevaplıyor; kaynak
göstermeden ve doğrulanmamış hiçbir bilgi sunmuyor.

Kurumunuzca kamuya açık olarak yayımlanan aşağıdaki verilere, yazılım üzerinden düzenli ve Kurumunuzun sistemlerini
yormayacak biçimde erişebilmek için izin ve teknik yol talep ediyorum.

**1. Kamu İhale Kurulu kararları**

- Uyuşmazlık kararları (öncelikli), düzenleyici kararlar ve varsa mahkeme kararları
- 01.01.2024 tarihinden bugüne kadarki kararlar; sonrasında günlük ya da haftalık güncelleme
- Karar metni ile birlikte: karar numarası, karar tarihi, başvuru konusu ihale (İKN), ihaleyi yapan idare,
  başvuru sahibi, karar sonucu

**2. EKAP'ta yayımlanan ihale dokümanları**

- 4734 ve 4735 sayılı Kanunlar kapsamındaki ihalelerin EKAP üzerinden bedelsiz görülebilen ihale dokümanları
  (idari şartname, teknik şartname, sözleşme tasarısı ve ekleri; zeyilnameler)
- 01.06.2024 tarihinden itibaren ilan edilen ihaleler; sonrasında günlük güncelleme
- Doküman ile birlikte: İKN, ihale adı, ihaleyi yapan idare, ihale türü ve usulü, ilan ve ihale tarihi
- Bu dokümanlar, ihale ilanlarında da belirtildiği üzere EKAP üzerinden bedelsiz olarak görülebilmektedir; talebim
  bunlara tek tek sorgulama yerine düzenli bir yoldan erişmekten ibarettir.

**3. Talep edilen erişim yolu (her iki konu için; Kurumunuzca uygun görülen)**

a) Kurumunuzca tanımlanacak kullanıcı/kota ile bir **veri servisi (API) erişimi**
b) Dönemsel olarak yayımlanacak **toplu veri seti** (örn. günlük ya da aylık dosya)
c) Mevcut sorgulama ekranlarına, Kurumunuzca belirlenecek hız ve kota sınırları içinde, Kurumunuzca verilecek bir
   erişim anahtarıyla **program erişimi izni**

**4. Taahhütlerim**

- Kurumunuzun belirleyeceği istek sıklığı ve kota sınırlarına uyulacak; sistemlerinize yük bindirecek erişim
  yapılmayacaktır. Toplu ilk yükleme, Kurumunuzun uygun göreceği saatlerde ve sürede yapılacaktır.
- Verinin kaynağı her kullanımda "Kamu İhale Kurumu" / "EKAP" olarak açıkça belirtilecektir.
- Ham karar metinleri ve ihale dokümanları üçüncü kişilere satılmayacak, toplu olarak yeniden dağıtılmayacaktır;
  yalnızca kullanıcının sorusuyla ilgili karara ya da dokümana atıf ve alıntı yapılacak, ihale dokümanı için
  kullanıcı EKAP'taki asıl kaydına yönlendirilecektir.
- İhaleye teklif verecek olanların dokümanı e-imza ile EKAP üzerinden indirme yükümlülüğü hakkında kullanıcılar
  açıkça bilgilendirilecek; yazılım bu yükümlülüğün yerine geçtiği izlenimini vermeyecektir.
- Karar metinlerinde ve ihale dokümanlarında yer alan kişisel veriler bakımından 6698 sayılı Kanun'a uygun hareket
  edilecek; Kurumunuzca yayımlanmış hâliyle işlenecek, ek bir kişisel veri türetilmeyecektir.
- Kurumunuzun uygun görmediği bir kullanım bildirilmesi hâlinde derhal durdurulacaktır.

**5. Gerekçe**

İhalelere Yönelik Başvurular Hakkında Yönetmelik'in 24 üncü maddesinin ikinci fıkrası "Kurumun internet sayfasında
yayımlanan Kurul kararlarına erişim ücretsizdir." hükmünü taşımaktadır. İhale dokümanları da ilanlarda belirtildiği
üzere EKAP üzerinden bedelsiz olarak görülebilmektedir. Talebim, hâlihazırda ücretsiz ve kamuya açık olarak
yayımlanan bu verilere, Kurumunuzun sistemlerini yormayacak teknik bir yoldan erişebilmekten ibarettir.

Kurul kararları, mevzuatın uygulamadaki karşılığını gösteren temel kaynaktır. İhale dokümanları ise isteklilerin
en çok hata yaptığı yeterlik şartlarını (iş deneyimi, belge, personel, teminat) içermektedir. Bu verilere
erişebilen bir karar destek sistemi, isteklilerin şartları doğru okumasına, eksik ya da hatalı teklif vermemesine
ve gereksiz şikâyet başvurularının azalmasına katkı sağlayacaktır; bu da hem idarelerin hem Kurumunuzun iş yükünü
hafifletecektir.

Gereğini bilgilerinize arz ederim.

[Ad Soyad]
[T.C. Kimlik No / Vergi No]
[Adres]
[Telefon] — [E-posta]
[Tarih]
