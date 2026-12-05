# CRM

Korxona rahbari va xodimlari uchun AI biznes operatsion platformasi: bir nechta korxona (multi-tenant), rolga qarab ishlaydigan boshqaruv paneli, vazifalar, tasdiqlash jarayoni va jamoa.

| Papka | Nima | Texnologiya |
| --- | --- | --- |
| [`backend/`](./backend) | API, biznes qoidalari, ma'lumotlar bazasi | Python 3.14, FastAPI, SQLAlchemy (async), MySQL, Alembic, Redis |
| [`ai-ops-platform/`](./ai-ops-platform) | Veb interfeys | Next.js 16, TypeScript, Tailwind CSS 4, Ant Design 6, next-intl |
| [`.github/workflows/`](./.github/workflows) | CI | GitHub Actions |
| [`docs/`](./docs) | Qilingan ishlar hisoboti | |

## Ishga tushirish

Kerak bo'ladi: Python 3.14, Node.js 20+, MySQL 8 (yoki Docker Desktop).

### 1-yo'l: Docker bilan (eng oson)

```powershell
cd backend
docker compose up --build
```

MySQL, Redis, Mailpit va API birga ko'tariladi, migratsiya va demo ma'lumotlar avtomatik. API: <http://localhost:8000/docs>, yuborilgan xatlar: <http://localhost:8025>.

### 2-yo'l: Docker'siz (Windows)

1. MySQL ishlab turgan bo'lsin. `backend\.env.example` dan `backend\.env` yarating (repoga kirmaydi) va kamida quyidagilarni yozing:

   ```
   DB_USERNAME=root
   DB_PASS=sizning_parolingiz
   SECRET_KEY=kamida_32_belgili_tasodifiy_kalit
   ```

   `aiops` bazasini qo'lda yaratish shart emas: `alembic upgrade head` uni o'zi yaratadi (testlar `aiops_test` ni ham).

2. Backend (birinchi marta):

   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements-dev.txt
   python -m alembic upgrade head
   python -m app.utils.seed
   ```

3. Backendni ishga tushirish (har safar, `backend` papkasidan):

   ```powershell
   cd backend
   .\.venv\Scripts\Activate.ps1
   uvicorn app.main:app --reload
   ```

   Server `backend` papkasidan ishga tushiriladi: `.env` va `alembic.ini` shu yerdan o'qiladi. Redis va SMTP shart emas: limit xotirada ishlaydi, parol tiklash va taklif tokeni development rejimida javobning o'zida qaytadi.
   Barcha endpointlar `/api/v1/` ostida, shartnoma: [docs/API.md](./docs/API.md).

### Frontend

Yangi terminalda:

```powershell
cd ai-ops-platform
npm install
copy .env.example .env.local
npm run dev
```

`.env.local` dagi `SESSION_SECRET=` ga kamida 32 belgili kalit yozing: `node -e "console.log(require('crypto').randomBytes(48).toString('base64url'))"`. Brauzerda <http://localhost:3000> ni oching.

### Testlar

- Backend: `cd backend`, `python -m pytest`
- Frontend: `npm run typecheck`, `npm run lint`, `npm run build`, keyin `npm run test:e2e` (batafsil: [frontend README](./ai-ops-platform/README.md))

## Demo hisoblar

| Rol | Email | Parol |
| --- | --- | --- |
| Admin | `admin@aiops.uz` | `Admin#2026` |
| Rahbar | `manager@aiops.uz` | `Manager#2026` |
| Xodim | `employee@aiops.uz` | `Employee#2026` |

Ikkinchi korxona (tenantlar ajralganini tekshirish uchun): `admin@beta.uz` / `Admin#2026`. Demo ma'lumotlarni backend seed'i yaratadi.

## Hujjatlar

- [Backend](./backend/README.md): tuzilma, API, muhitlar, migratsiyalar, testlar.
- [Frontend](./ai-ops-platform/README.md): tuzilma, rollar, skriptlar, E2E testlar.
- [API shartnomasi](./docs/API.md): frontend va mobil jamoa uchun endpointlar, tokenlar, xato kodlari.
- [1-ish hisoboti](./docs/1-ish.md): qilingan ishlar tartib bilan.
- [2-ish hisoboti](./docs/2-ish.md): review tuzatishlari, autentifikatsiya va korxonalar (multi-tenant).
- [3-ish hisoboti](./docs/3-ish.md): frontendni backendga ulash, hujjatlar, audit, sozlamalar va tahlil API'lari.
