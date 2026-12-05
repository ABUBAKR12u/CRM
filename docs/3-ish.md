# 3-ish hisoboti

Vazifa: frontendni (`ai-ops-platform`) yangi backendga ulash. Frontend kodi kelishuvga ko'ra GitHub'ga yuklanmadi, faqat lokal ulandi. Repozitoriyaga backend, hujjatlar va hisobot kiradi.

## Qilingan ishlar

### Backend: frontendga yetishmagan API'lar

- **Hujjatlar** (`/documents/`): yaratish, ro'yxat (turi bo'yicha filtr), ko'rish, o'chirish. Admin hammasini ko'radi, rahbar o'z jamoasinikini, qolganlar umumiy va o'zinikini. O'chirishni faqat admin yoki egasi qila oladi.
- **Audit jurnali** (`/audit/`, faqat admin): xodim taklif qilish, tahrirlash va o'chirish, vazifa, hujjat, sozlamalar, profil va parol o'zgarishlari yoziladi. Har bir yozuv korxonaga bog'langan.
- **Sozlamalar**: `organizations` jadvaliga `ai_enabled` va `email_notifications` qo'shildi, `PUT /organizations/current` ularni ham saqlaydi.
- **Tahlil** (`/dashboard/analytics`, admin va rahbar): jami ko'rsatkichlar, holat, bo'lim va xodim kesimida.
- **Panel statistikasi** (`/dashboard/stats`): haqiqiy faol sessiyalar soni, shu haftada bajarilganlar, jamoa va shaxsiy samaradorlik foizi. Frontenddagi qattiq yozilgan "42", "88%", "91%" raqamlari shular bilan almashtirildi.
- **`/auth/me`** endi `membership` qaytaradi: bo'lim, filial, rahbar va uning ismi.
- Migratsiya: `989286211c2c` (`documents`, `audit_logs` jadvallari va ikki yangi ustun).

### Frontend (lokal, GitHub'ga yuklanmagan)

- Mock ombor (`src/lib/mock/`, `src/lib/data/store.ts`) olib tashlandi. Barcha sahifalar va API route'lar backenddan o'qiydi.
- Sessiya: backend tokenlari imzolangan httpOnly cookie ichida. Access token tugashidan oldin `proxy.ts` uni yangilaydi; bir vaqtdagi so'rovlar bitta refresh'ni bo'lishadi.
- "Foydalanuvchi qo'shish" endi taklif yaratadi. Admin taklif havolasini nusxalay oladi, kutilayotgan takliflarni ko'radi va bekor qiladi.
- Yangi sahifa: `/{locale}/accept-invite`. Yangi foydalanuvchi ism va parol kiritadi, mavjud foydalanuvchi joriy parolini kiritadi.
- Bildirishnomalar vazifalar holatidan yig'iladi. O'qilgani brauzerda saqlanadi.
- Uch tilga (uz, ru, en) yangi matnlar qo'shildi, "namunaviy ma'lumot" va "mock rejim" haqidagi eski matnlar olib tashlandi.

## Test natijalari

Backend (`backend` papkasidan):

```
ruff check .            All checks passed!
ruff format --check .   70 files already formatted
alembic check           No new upgrade operations detected.
pytest                  59 passed in 74.34s, coverage 94%
```

| Yangi testlar | Nimani tekshiradi |
| --- | --- |
| `test_documents.py` | Rol bo'yicha ko'rinish, o'chirish huquqi, boshqa korxona hujjati yashirinligi |
| `test_audit.py` | Amallar yozilishi va faqat o'z korxonasida ko'rinishi, sozlamalar, tahlil |
| `test_members.py::test_me_contains_membership_details` | `/auth/me` dagi bo'lim va rahbar |
| `test_tasks.py::test_team_and_dashboard` | Faol sessiyalar, haftalik bajarilganlar va foizlar |

Frontend: `typecheck`, `lint`, `check:i18n` va `build` xatosiz o'tdi.

Uchidan-uchiga tekshiruv (ishlab turgan backend va frontend'ning production build'i, brauzer o'rnida HTTP mijoz, `ACCESS_TOKEN_MINUTES=2`): **73/73**. Tekshirilganlar:

- uch rol bilan kirish, har bir rolning sahifalari ochilishi va yopiq bo'limlarga kira olmasligi;
- vazifa oqimi: yaratish, ishga olish, topshirish, xodim o'zi tasdiqlay olmasligi, rahbar tasdiqlashi, o'chirish;
- hujjatlar: shaxsiy hujjatni rahbar ko'rishi, lekin o'chira olmasligi;
- sozlamalar: faqat admin o'zgartiradi, o'zgarish audit jurnalida chiqadi;
- taklif: yaratish, havola orqali hisob ochish, kuchsiz parolni rad etish, havola bir marta ishlashi, bloklangan xodim sessiyasi to'xtashi, taklifni bekor qilish;
- profil, parol almashtirishda noto'g'ri joriy parol, AI chat, parolni tiklash;
- token yangilanishi: 70 soniyadan keyin sahifa va API ishlaydi, sessiya cookie'si almashadi;
- chiqish va undan keyin himoyalangan sahifaga yo'naltirish.

Brauzerda (Playwright, 1440 va 390 px) panel, foydalanuvchilar, taklif oynasi, taklif sahifasi va bildirishnomalar ko'rib chiqildi, konsolda xato yo'q.

## Muammolar

- Uchidan-uchiga tekshiruvda token yangilanganda yangi cookie brauzerga qaytmagani aniqlandi. Sabab: `proxy.ts` ni qayta yozganimda `matcher` satridagi `\\.` bitta `\.` bo'lib qolgan. JS satrida bu `.` ga aylanadi va proxy deyarli hech bir sahifada ishlamaydi. Yangilash sahifa ichida bajarilgan, lekin cookie saqlanmagan. 60 soniyadan keyin eski refresh token qayta ishlatilsa, backend butun sessiyani yopardi.
- Chromium'da o'zbek tili uchun `Intl.RelativeTimeFormat` ma'lumoti yo'q: bildirishnoma vaqti "-1 min" bo'lib chiqardi. Bu asl frontendda ham bor edi.
- `scripts/check-i18n.mjs` Windows'da yo'lni `C:\C:\...` qilib yig'ardi.
- Frontendning Playwright testlari (`npm run test:e2e`) mock ma'lumotlarga yozilgan.

## Yechim

- `matcher` tuzatildi (`.*\\..*`), qayta build qilindi va tekshiruv takrorlandi: proxy endi tokenni yangilaydi va cookie'ni almashtiradi.
- Nisbiy vaqt tarjima kalitlari orqali chiqariladi (`notifications.ago.*`, ruscha ko'plik shakllari bilan).
- `check-i18n.mjs` da yo'l `fileURLToPath` bilan olinadi.

## Keyingi qadamlar

- Frontend Playwright testlarini haqiqiy backendga moslash (backend va seed bilan ishga tushadigan qilib).
- Taklif va parol tiklash xatlari uchun SMTP sozlash. Hozir havola admin oynasida ko'rsatiladi.
- Production'da frontend oldiga nginx qo'yib `FRONTEND_TRUST_PROXY=true` qilish, aks holda login limiti barcha foydalanuvchilar uchun umumiy bo'ladi.
- AI Engine bilan integratsiya.
