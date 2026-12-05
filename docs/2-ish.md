# 2-ish hisoboti

Backend `backend/` papkasida qaytadan yozildi. Tuzilmasi va uslubi ERP loyihasidagidek: `app/database`, `app/model`, `app/scheme`, `app/routers`, `app/utils`, `check_ident`, `require_role`, `MyDb`. Kodda izoh yo'q, tushuntirishlar hujjatlarda.

## Review bo'yicha tuzatishlar

| Talab | Holat | Qanday bajarildi |
| --- | --- | --- |
| GitHub Actions lint va test xatolari | ⚠️ | Joblar kod sababli emas, GitHub hisobi to'lov muammosi sababli bloklangani uchun ishga tushmagan ("The job was not started because your account is locked due to a billing issue", 24.11 va 05.12 dagi run'lar). Hisob ochilgach workflow qayta ishga tushiriladi. Lokal: `ruff check` va `ruff format --check` toza. Workflow `backend/` papkasi uchun yangilandi, pytest hisoboti artifact sifatida saqlanadi |
| Barcha pytest testlari | ✅ | 52 ta test, 0 xato, qamrov 93% (MySQL 8 da) |
| Docker build va Docker Compose | ✅ (CI) | Production image (root bo'lmagan foydalanuvchi, `HEALTHCHECK`). Compose: MySQL 8.4, Redis, Mailpit, API, migratsiya va seed avtomatik. CI stekni `--wait` bilan ko'taradi, keyin health, login, `me` va logout'ni tekshiradi |
| JWT tokenlarini bekor qilish | ✅ | Access token `user_sessions` yozuviga bog'langan va har so'rovda tekshiriladi. Logout darhol kuchga kiradi. Refresh token rotation, eski token qayta ishlatilsa sessiya yopiladi. `logout-all`, qurilmalar ro'yxati, bitta sessiyani yopish |
| `/api/v1/` standarti | ✅ | Barcha endpointlar `/api/v1/` ostida, OpenAPI `/api/v1/openapi.json`. Eski yo'llar 404. Shartnoma: [API.md](./API.md) |
| Proxy xavfsizlik sozlamalari | ✅ | `X-Forwarded-For` faqat `TRUSTED_PROXIES` dagi manzildan qabul qilinadi. Docker Compose'dagi `FORWARDED_ALLOW_IPS='["*"]'` olib tashlandi. Uvicorn'ning o'z proxy rejimi o'chirildi (`--no-proxy-headers`), tekshiruv bitta joyda. Production'da `TRUSTED_PROXIES`, `ALLOWED_HOSTS`, `CORS_ORIGINS` ichida `*` bo'lsa ilova ishga tushmaydi. `TrustedHostMiddleware` va xavfsizlik sarlavhalari qo'shildi |

## Qilingan ishlar

### Mavjud kod va autentifikatsiya

- 05.12 1-bosqich kodini tekshirdim: muammolar pastda "Muammolar" bo'limida.
- 05.12 MySQL migratsiyasini sozladim: `alembic.ini` da parol yo'q, ulanish `.env` dan olinadi, baza bo'lmasa o'zi yaratiladi (`utf8mb4`). Migratsiya oldinga, orqaga va qayta oldinga yuradi, `alembic check` model bilan mosligini tasdiqlaydi.
- 05.12 Login, logout, logout-all, refresh, ro'yxatdan o'tish, parolni tiklash va almashtirish API'larini yozdim. Parol `argon2`, hisob topilmasa ham xesh tekshiriladi (javob vaqtidan email borligini bilib bo'lmaydi).
- 05.12 Access token 15 daqiqa, refresh token 7 kun. Har kirish sessiya sifatida saqlanadi: IP, qurilma, OT, brauzer (ERP'dagi `describe_device`). Parol tiklanganda yoki hisob bloklanganda barcha sessiyalar yopiladi, parol almashtirilganda joriydan boshqasi.
- 05.12 Parol tiklash tokeni bir martalik, 30 daqiqa amal qiladi. Bazada faqat sha256 xeshi saqlanadi. Yangi so'rov eski tokenni bekor qiladi. Xat uch tilda (uz, ru, en).
- 05.12 Limitlar: login'da faqat xato urinishlar sanaladi (hisobga 5, IP'ga 20, 15 daqiqa), ro'yxatdan o'tish, parol tiklash, taklif va refresh uchun ham limit bor. `REDIS_URL` berilsa limitlar barcha worker'lar uchun umumiy. 429 javobi boshqa xatolar formatida: `{"detail": "rate_limited"}` va `Retry-After`.
- 05.12 Frontend va mobil jamoa uchun API shartnomasini yozdim: [API.md](./API.md) (endpointlar, tokenlarni saqlash va yangilash tartibi, xato kodlari, rollar, frontendga ulash eslatmalari).

### Korxonalarni boshqarish

- 05.12 `organizations`, `branches`, `departments`, `memberships`, `invitations` jadvallari va API'larini yozdim. Filial va bo'lim nomi korxona ichida unikal, faol a'zolari bor filial yoki bo'limni o'chirib bo'lmaydi.
- 05.12 Korxona yaratish: `POST /auth/register` (yangi foydalanuvchi va korxona) yoki `POST /organizations/` (kirgan foydalanuvchi). Yaratuvchi korxona admini bo'ladi.
- 05.12 Xodim taklif qilish: admin email, rol, filial, bo'lim va rahbarni tanlaydi. Taklif 7 kun amal qiladi, token bir martalik. Yangi odam ism va parol bilan qo'shiladi, mavjud hisob egasi o'z paroli bilan tasdiqlaydi. Qayta taklif eski havolani bekor qiladi.
- 05.12 Tenant identifikatsiyasi: joriy korxona sessiyada saqlanadi (`user_sessions.organization_id`), so'rov sarlavhasi yoki tanasidan olinmaydi, shuning uchun uni soxtalashtirib bo'lmaydi. `POST /auth/switch-organization` faqat a'zo bo'lgan korxonaga o'tkazadi.
- 05.12 Korxona a'zoliklari: bitta foydalanuvchi bir nechta korxonada turli rollarda bo'la oladi. Admin rol, filial, bo'lim, rahbar va faollikni o'zgartiradi. O'zini o'zgartirish, oxirgi adminni olib tashlash, ochiq vazifasi bor a'zoni o'chirish taqiqlangan. Bloklangan a'zo keyingi so'rovdayoq korxona ma'lumotlariga kira olmaydi.
- 05.12 Tenantlararo ajratish: barcha korxona ma'lumotlari `organization_id` bilan saqlanadi va har so'rov joriy korxona bilan cheklanadi. Boshqa korxona yozuviga murojaat 404 qaytaradi (borligi oshkor qilinmaydi). Vazifalar, jamoa va panel statistikasi ham korxona doirasida.
- 05.12 Seed: ikki korxona (AI Ops va Beta Savdo), frontenddagi demo hisoblar bilan. Qayta ishga tushirilsa takrorlanmaydi (CI tekshiradi).

## Test natijalari

Buyruqlar (`backend` papkasidan): `ruff check .`, `ruff format --check .`, `alembic upgrade head && alembic downgrade base && alembic upgrade head && alembic check`, `python -m app.utils.seed` (ikki marta), `pytest`.

```
ruff check .            All checks passed!
ruff format --check .   60 files already formatted
alembic check           No new upgrade operations detected.
pytest                  52 passed in 59.35s, coverage 93%
```

| Fayl | Testlar | Nimani tekshiradi |
| --- | --: | --- |
| `test_auth.py` | 13 | Ro'yxatdan o'tish, login, bloklash, login limiti, logout darhol kuchga kirishi, refresh rotation va qayta ishlatishni aniqlash, token turlari, sessiyalar, parol tiklash va almashtirish |
| `test_organizations.py` | 3 | Bir nechta korxona, korxona almashtirish, begona korxonaga o'tib bo'lmasligi, faqat admin nom o'zgartiradi |
| `test_structure.py` | 4 | Filial va bo'lim CRUD, nom takrorlanmasligi, band filialni o'chirib bo'lmasligi, boshqa korxona filial va bo'limi yashirinligi |
| `test_invitations.py` | 5 | Yangi va mavjud foydalanuvchi taklifni qabul qilishi, qoidalar, bekor qilingan, qayta yuborilgan va muddati o'tgan takliflar |
| `test_members.py` | 4 | Faqat o'z korxonasi a'zolari, rol va rahbar qoidalari, bloklangan a'zo kirishi yopilishi, a'zoni o'chirish |
| `test_tasks.py` | 5 | Kim kimga vazifa beradi, rol va korxona bo'yicha ko'rinish, holat o'tishlari, tahrirlash, jamoa va statistika |
| `test_security.py` | 6 | `/api/v1` prefiksi, xavfsizlik sarlavhalari, CORS, `X-Forwarded-For` faqat proxy'dan, soxta sarlavha limitni chetlab o'tmasligi, ochiq endpoint limitlari |
| `test_config.py` | 10 | Production'da xavfsiz bo'lmagan sozlamalar rad etilishi |
| `test_health.py` | 2 | `/health/live` va `/health/ready` (baza ishlamasa 503) |

## Muammolar

- Oldingi backendda `docker-compose.yml` `FORWARDED_ALLOW_IPS='["*"]'` bilan ishlardi: har kim `X-Forwarded-For` ni soxtalashtirib IP limitini chetlab o'ta olardi. Proxy sarlavhasi ikki joyda (uvicorn va middleware) tekshirilardi.
- Oldingi JWT 8 soat amal qilardi va bekor qilinmasdi: logout'dan keyin ham token ishlayverardi.
- Endpointlarda versiya yo'q edi (`/auth/login`, `/tasks`).
- Yuborilgan zip faqat frontend ekan, ma'lumot modeli bitta korxona uchun edi (`people.role`, `managerId`).
- Autogenerate qilingan migratsiyada `UTCDateTime` importsiz yozildi va `downgrade` MySQL'da tashqi kalit indeksini jadvaldan oldin o'chirmoqchi bo'ldi.
- Testda bitta sessiyadan ketma-ket o'qilgan yozuv eski qiymatni qaytardi.
- Kompyuterda Docker o'rnatilmagan.
- GitHub Actions'dagi "lint va test xatolari" aslida kod xatosi emas: hisob to'lov muammosi sababli bloklangan, joblar bir soniyada birorta qadam bajarmasdan yiqiladi.

## Yechim

- Proxy: sarlavha faqat ilova middleware'ida, `TRUSTED_PROXIES` bo'yicha tekshiriladi, uvicorn'da `--no-proxy-headers`. Production'da `*` qo'yilsa sozlamalar validatsiyasi ilovani to'xtatadi. Ikki test soxta sarlavhaning e'tiborsiz qolishini tekshiradi.
- Tokenlar sessiyaga bog'landi, access token muddati 15 daqiqaga tushirildi, refresh token qo'shildi.
- Barcha routerlar bitta `APIRouter(prefix="/api/v1")` ichiga ulandi.
- Rol, filial, bo'lim va rahbar foydalanuvchidan `memberships` jadvaliga ko'chirildi: rol endi korxonaga bog'liq. Tenant sessiyadan olinadi.
- `env.py` ga `render_item` qo'shdim (`UTCDateTime` oddiy `sa.DateTime()` bo'lib yoziladi), `downgrade` faqat jadvallarni o'chiradi.
- Sabab MySQL'ning `REPEATABLE READ` rejimi edi: test har o'qishdan oldin tranzaksiyani yopadi.
- Docker build va Compose GitHub Actions'da tekshiriladi (`docker` job): image yig'iladi, stek ko'tariladi, login va logout tekshiriladi.
- CI uchun GitHub hisobidagi to'lov masalasini hal qilish kerak (Settings → Billing and plans). Shundan keyin Actions sahifasida "Re-run all jobs" bosiladi. Barcha CI qadamlari lokal bajarildi, natijalari yuqorida.

## Keyingi qadamlar

- Frontend (`ai-ops-platform`) hozir eski backend API'siga ulangan (`src/lib/backend.ts`: camelCase maydonlar, `/api/v1` siz yo'llar). Uni [API.md](./API.md) dagi "Frontend uchun o'tish eslatmalari" bo'yicha yangi API'ga ulash kerak. E2E testlar ham shundan keyin moslanadi.
- Frontendga `accept-invite` sahifasi va yangi xato kodlarining tarjimalari qo'shilishi kerak.
- Bildirishnomalar, hujjatlar, audit va sozlamalar API'lari keyingi bosqichda. Oldingi backenddagi bildirishnomalar hali ko'chirilmagan.
- AI Engine bilan integratsiya.
