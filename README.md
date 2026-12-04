# أدوات WarEra
موقع ثابت يعرض بيانات من API وارا الرسمي (تُحدَّث كل ساعة عبر GitHub Actions):
الأسعار، دفتر الأوامر، لاعبو المغرب، المعارك، الترتيب، عروض العمل، حاسبة الربحية.
لتغيير الدولة: متغير WARERA_COUNTRY في update.yml. مفتاح API اختياري سرّ GitHub باسم WARERA_API_KEY.

الملفات التي ينتجها السكربت: data.json، history.json (تاريخ الأسعار)، map.json، config.json.

## فرص السوق وتنبيهات تيليغرام
- تبويب «فرص السوق» يقارن سعر كل مورد بتاريخه (history.json) ويُظهر إشارات شراء/بيع إحصائية.
- التنبيهات: `alerts.py` يعمل بعد كل تحديث. الإعدادات في `alerts.json` (عتبات تلقائية + حدود خاصة `buy_below` و `sell_above` لكل مورد).
- لتفعيل تيليغرام: أنشئ بوتاً عبر @BotFather، ثم أضف في GitHub (Settings → Secrets and variables → Actions) السرّين `TELEGRAM_BOT_TOKEN` و `TELEGRAM_CHAT_ID`. أرسل رسالة للبوت أولاً ثم احصل على chat_id من `https://api.telegram.org/bot<TOKEN>/getUpdates`.
- لا تضع المفتاح في أي ملف داخل المستودع. هذه إشارات إحصائية وليست نصيحة مالية.
