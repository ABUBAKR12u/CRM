# AI Ops Platform — backend

FastAPI, SQLAlchemy (async) va MySQL asosidagi API. Frontend (`ai-ops-platform`, Next.js) shu API'ga ulanadi.
Tuzilishi va kod yozish uslubi o'quv markaz ERP loyihasidagidek: `app/database`, `app/model`, `app/scheme`, `app/routers`, `app/utils`.

Barcha endpointlar `/api/v1/` ostida. To'liq shartnoma (frontend va mobil jamoa uchun): [docs/API.md](../docs/API.md).
Interaktiv hujjat: <http://127.0.0.1:8000/docs>.

## Ishga tushirish

### Docker bilan

```bash
cd backend
docker compose up --build
```

MySQL, Redis, Mailpit va API birga ko'tariladi; migratsiya va demo ma'lumotlar avtomatik. API: <http://localhost:8000/docs>, yuborilgan xatlar: <http://localhost:8025>.

### Docker'siz (Windows)

Barcha buyruqlar `backend` papkasidan.

1. Kutubxonalar: `pip install -r requirements-dev.txt` (Python 3.14).
2. `.env.example` dan `.env` yarating va `DB_USERNAME`, `DB_PASS`, `SECRET_KEY` ni to'ldiring. Bazani qo'lda yaratish shart emas.
3. Migratsiya: `python -m alembic upgrade head`.
4. Demo ma'lumotlar (ixtiyoriy): `python -m app.utils.seed`.
5. Server: `python -m uvicorn app.main:app --reload`.

Demo hisoblar (frontenddagi bilan bir xil):

| Korxona | Email | Parol | Rol |
| --- | --- | --- | --- |
| AI Ops | `admin@aiops.uz` | `Admin#2026` | admin |
| AI Ops | `manager@aiops.uz` | `Manager#2026` | manager |
| AI Ops | `employee@aiops.uz` | `Employee#2026` | employee |
| Beta Savdo | `admin@beta.uz` | `Admin#2026` | admin |

## Muhit o'zgaruvchilari (`.env`)

| Nomi | Standart | Vazifasi |
| --- | --- | --- |
| `ENVIRONMENT` | `development` | `production` da xavfsizlik tekshiruvlari yoqiladi |
| `DEBUG`, `DOCS_ENABLED` | `false`, `true` | Xato tafsilotlari va `/docs` |
| `DB_USERNAME`, `DB_PASS`, `DB_HOST`, `DB_PORT`, `DB_NAME` | `root`, bo'sh, `127.0.0.1`, `3306`, `aiops` | MySQL |
| `TEST_DB_NAME` | `aiops_test` | Testlar bazasi |
| `SECRET_KEY` | majburiy | JWT imzosi, kamida 32 belgi: `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `ALGORITHM` | `HS256` | `HS256`, `HS384` yoki `HS512` |
| `ACCESS_TOKEN_MINUTES`, `REFRESH_TOKEN_DAYS` | `15`, `7` | Token muddatlari |
| `RESET_TOKEN_MINUTES`, `INVITE_DAYS` | `30`, `7` | Parol tiklash va taklif muddati |
| `CORS_ORIGINS`, `ALLOWED_HOSTS` | localhost:3000, `["*"]` | JSON ro'yxat; production'da `*` taqiqlangan |
| `TRUSTED_PROXIES` | `["127.0.0.1"]` | Faqat oldidagi reverse proxy IP'lari |
| `REDIS_URL` | bo'sh | Production'da majburiy (umumiy limitlar) |
| `RATE_LIMIT_ENABLED` | `true` | Limitlarni o'chirish (faqat lokal sinov uchun) |
| `FRONTEND_URL` | `http://localhost:3000` | Xatlardagi havolalar uchun |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_TLS`, `SMTP_FROM` | | Pochta; production'da `SMTP_HOST` majburiy |

Redis va SMTP lokal ishda shart emas: limit xotirada ishlaydi, parol tiklash va taklif tokeni javobning o'zida qaytadi (faqat `ENVIRONMENT=development`).

## Tekshiruvlar

```bash
ruff check . && ruff format --check .
python -m alembic upgrade head && python -m alembic downgrade base && python -m alembic upgrade head && python -m alembic check
pytest
```

Testlar haqiqiy MySQL'da ishlaydi (`TEST_DB_NAME`, standart `aiops_test`; o'zi yaratiladi). GitHub Actions (`../.github/workflows/backend-ci.yml`) shularni bajaradi, keyin Docker image va Docker Compose stekini ko'tarib, login/logout'ni tekshiradi.

## Autentifikatsiya va sessiyalar

- Login: `POST /api/v1/auth/login` (form: `username` = email, `password`). Javobda `access_token` (15 daqiqa) va `refresh_token` (7 kun).
- Har bir kirish `user_sessions` jadvalida sessiya (IP, qurilma, OT, brauzer). Access token sessiyaga bog'langan va har so'rovda tekshiriladi, shuning uchun **logout darhol kuchga kiradi**: `revoked_at` qo'yilgan sessiyaning tokeni keyingi so'rovdayoq 401 oladi.
- Refresh token har safar almashadi (rotation). Eski refresh token qayta ishlatilsa, o'g'irlangan deb hisoblanadi va butun sessiya yopiladi (`tokenReused`).
- `logout-all`, parol tiklash va bloklash barcha sessiyalarni yopadi; parol almashtirish esa joriy sessiyadan boshqasini.
- Parol tiklash va taklif tokenlari bir martalik, bazada faqat sha256 xeshi saqlanadi.
- Login'da faqat muvaffaqiyatsiz urinishlar sanaladi: IP bo'yicha 20 ta, hisob bo'yicha 5 ta, 15 daqiqada. `REDIS_URL` berilsa limitlar barcha worker'lar uchun umumiy.

## Korxonalar (multi-tenant)

- `organizations` — korxona. Yaratgan foydalanuvchi uning admini bo'ladi (`POST /auth/register` yoki `POST /organizations/`).
- `branches`, `departments` — filial va bo'limlar, har biri bitta korxonaga tegishli; nomi korxona ichida unikal.
- `memberships` — foydalanuvchining korxonadagi a'zoligi: rol (`admin`, `manager`, `employee`), filial, bo'lim, rahbar. Bitta foydalanuvchi bir nechta korxonada turli rollarda bo'la oladi.
- `invitations` — xodim taklif qilish. Admin email bo'yicha taklif yuboradi, xodim havola orqali parol qo'yib qo'shiladi (mavjud hisob bo'lsa, o'z paroli bilan tasdiqlaydi).
- **Tenant identifikatsiyasi:** joriy korxona sessiyada saqlanadi (`user_sessions.organization_id`), so'rov sarlavhasi yoki tanasidan olinmaydi. Almashtirish: `POST /auth/switch-organization` (faqat a'zo bo'lgan korxonaga).
- **Ma'lumot ajratilishi:** har bir korxona ma'lumoti (`tasks`, `branches`, `departments`, `memberships`, `invitations`) `organization_id` bilan saqlanadi va barcha so'rovlar joriy korxona bilan cheklanadi. Boshqa korxona yozuviga murojaat `404` qaytaradi (borligi ham oshkor qilinmaydi). Testlar (`tests/test_structure.py`, `test_tasks.py`, `test_members.py`) buni har bir bo'lim uchun tekshiradi.

## Xavfsizlik sozlamalari

- `TRUSTED_PROXIES` — `X-Forwarded-For` faqat shu manzillardan kelsa qabul qilinadi. Boshqa manzildan kelgan sarlavha e'tiborsiz qoldiriladi, shuning uchun uni soxtalashtirib IP limitini chetlab o'tib bo'lmaydi. Uvicorn'ning o'z proxy rejimi o'chirilgan (`--no-proxy-headers`), tekshiruv bitta joyda.
- `ALLOWED_HOSTS`, `CORS_ORIGINS` — production'da `*` taqiqlangan; `ENVIRONMENT=production` da `DEBUG`, `*`, `REDIS_URL` va `SMTP_HOST` yo'qligi ilovani ishga tushirmaydi.
- Javob sarlavhalari: `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, API'da `Cache-Control: no-store`, production'da HSTS.
