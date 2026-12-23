# استوديو التقاط إشارات الراديو والطائرات والصوت (RTL-SDR Companion)

يتضمن هذا المجلد أداة Python اختيارية (`sdr_monitor.py`) للعمل مع أجهزة استقبال **RTL-SDR** الحقيقية عند تشغيلها محلياً على حاسوبك.

## تنبيه قانوني وتقني مهم
- يدعم هذا المشروع استقبال **الإشارات العامة غير المشفّرة** (مثل بث `FM`، إشارات الطائرات `ADS-B 1090 MHz`، وهواة اللاسلكي) بالإضافة إلى **تسجيل الصوت المحلي بموافقة الأطراف** (الميكروفون أو مدخل `Line-In`).
- لا يمكن — ولا يصح قانونياً — استخدام هذه الأدوات لاعتراض المكالمات الهاتفية الخاصة (GSM/LTE/5G) أو الاتصالات المشفّرة.
- تحقّق دائماً من اللوائح التنظيمية المحلية في بلدك بشأن استقبال نطاقات الطيران أو الملاحة البحرية أو استخدام أجهزة الراديو.

## المتطلبات عند الاستخدام مع جهاز RTL-SDR فعلي
1. جهاز استقبال **RTL-SDR** (شريحة `RTL2832U` + `R820T2`) وهوائي مناسب للتردد:
   - `1090 MHz` لإشارات الطائرات `ADS-B`.
   - هوائي VHF (`118–137 MHz` أو `88–108 MHz`) للطيران وإذاعة FM.
2. تثبيت مكتبات Python عند الحاجة:
   ```bash
   pip install pyrtlsdr numpy sounddevice
   ```
3. لتشغيل رادار الطائرات الحقيقي `ADS-B` محلياً، ثبّت `readsb` أو `dump1090` ليوفّر ملف `http://localhost:8080/data/aircraft.json`.

## أمثلة التشغيل

### 1) تجربة فورية بدون جهاز (Demo Mode)
```bash
python3 sdr_monitor.py scan --band airband --demo --out scan_results.json
python3 sdr_monitor.py adsb --demo --out aircraft_snapshot.json
python3 sdr_monitor.py record --seconds 3 --demo --out demo_capture.wav
```

### 2) الاستخدام مع جهاز RTL-SDR متصل
```bash
# مسح نطاق الطيران العام (أو fm / marine / ham2m / ham70cm)
python3 sdr_monitor.py scan --band fm --out fm_peaks.json

# جلب لقطة حقيقية من dump1090 ثم لصق محتواها في تبويب «رادار الطائرات» بالتطبيق
python3 sdr_monitor.py adsb --url http://localhost:8080/data/aircraft.json --out aircraft_snapshot.json

# تسجيل 15 ثانية من الميكروفون أو مدخل Line-In الموصول بمستقبل راديو
python3 sdr_monitor.py record --seconds 15 --out voice_capture.wav
```
