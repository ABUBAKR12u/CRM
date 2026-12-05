# API shartnomasi (frontend va mobil jamoa uchun)

Versiya: **v1**. Asosiy manzil: `https://<api-domen>/api/v1`. Mashina o'qiydigan to'liq sxema: `GET /api/v1/openapi.json` (Swagger: `/docs`).

## Umumiy qoidalar

- Format: JSON, UTF-8. Maydon nomlari `snake_case`. Sana `YYYY-MM-DD`, vaqt ISO 8601 UTC (`2026-12-05T10:30:00Z`).
- Autentifikatsiya: `Authorization: Bearer <access_token>`. Faqat login so'rovi form formatida (`application/x-www-form-urlencoded`), qolganlari JSON.
- Korxona (tenant) so'rovda yuborilmaydi: u sessiyada saqlanadi. Korxonani almashtirish: `POST /auth/switch-organization`.
- Muvaffaqiyatli o'chirish/amal: `{"msg": "..."}`.
- Xato: `{"detail": "<kod>"}` va HTTP status. Validatsiya xatosi (422) FastAPI formatida: `{"detail": [{"loc": [...], "msg": "...", "type": "..."}]}`; parol qoidasi buzilsa `msg` ichida `passwordWeak`, parollar mos kelmasa `passwordMismatch`.
- Ro'yxatlar: `members` va `tasks` sahifalangan: `?page=1&size=50` (max 100), javob `{"items": [...], "total", "page", "size", "pages"}`. Qolganlari oddiy massiv.

### Tokenlar

| Token | Muddat | Qayerda saqlash |
| --- | --- | --- |
| `access_token` | 15 daqiqa (`expires_in` soniyada) | Xotirada / Next.js server sessiyasida |
| `refresh_token` | 7 kun, har ishlatilganda yangisi beriladi | httpOnly cookie (web) yoki xavfsiz ombor (mobil: Keychain/Keystore) |

401 kelganda bitta marta `POST /auth/refresh` qiling va so'rovni takrorlang. Refresh ham 401 bersa, login sahifasiga yuboring.
**Muhim:** refresh token bir martalik. Eskisi qayta yuborilsa sessiya yopiladi (`tokenReused`), shuning uchun parallel so'rovlarda refresh'ni bitta joydan (navbat bilan) bajaring.

### Xato kodlari

| Kod | Status | Ma'nosi |
| --- | --- | --- |
| `unauthorized` | 401 | Token yo'q, muddati o'tgan yoki sessiya yopilgan |
| `invalidCredentials` | 401 | Email yoki parol noto'g'ri (qaysi biri ekani aytilmaydi) |
| `invalidToken` | 401/400 | Refresh (401), parol tiklash yoki taklif tokeni (400) yaroqsiz |
| `tokenReused` | 401 | Eski refresh token qayta ishlatildi, sessiya yopildi |
| `blocked` | 403 | Hisob bloklangan |
| `forbidden` | 403 | Rolga ruxsat yo'q yoki korxonadagi a'zolik o'chirilgan |
| `noOrganization` | 403 | Foydalanuvchi hech bir korxonaga a'zo emas (korxona yaratishi yoki taklif kutishi kerak) |
| `notFound` | 404 | Yo'q yoki boshqa korxonaga tegishli |
| `emailTaken` | 409 | Email band |
| `nameTaken` | 409 | Filial/bo'lim nomi korxonada band |
| `alreadyMember` | 409 | Foydalanuvchi allaqachon shu korxonada |
| `selfAction` | 409 | O'z rolini o'zgartirish, o'zini bloklash/o'chirish |
| `lastAdmin` | 409 | Oxirgi faol adminni o'zgartirib bo'lmaydi |
| `hasOpenTasks` | 409 | Yopilmagan vazifasi bor a'zoni o'chirib bo'lmaydi |
| `inUse` | 409 | Filial/bo'limga faol a'zolar biriktirilgan |
| `invalidTransition` | 409 | Vazifa holatini bunday o'zgartirib bo'lmaydi |
| `invalidAssignee` | 400 | Bu odamga vazifa berib bo'lmaydi |
| `invalidManager` | 400 | Rahbar shu korxonadagi faol `manager` emas |
| `invalidBranch`, `invalidDepartment` | 400 | Filial/bo'lim boshqa korxonaniki |
| `noteRequired` | 400 | Vazifani qaytarishda izoh (kamida 3 belgi) majburiy |
| `wrongPassword` | 400 | Joriy parol noto'g'ri |
| `nameRequired`, `passwordWeak` | 400 | Taklifni yangi hisob bilan qabul qilishda |
| `empty` | 400 | Yangilash uchun maydon yuborilmadi |
| `rate_limited` | 429 | Juda ko'p urinish, `Retry-After` sarlavhasida necha soniyadan keyin |

Frontend `src/messages/*.json` dagi `apiErrors.<kod>` kalitlariga yangi kodlarni qo'shishi kerak: `invalidCredentials`, `invalidToken`, `tokenReused`, `blocked`, `noOrganization`, `nameTaken`, `alreadyMember`, `inUse`, `invalidBranch`, `invalidDepartment`, `nameRequired`, `passwordWeak`.

## Rollar

| Imkoniyat | admin | manager | employee |
| --- | :-: | :-: | :-: |
| Korxona nomi, filiallar, bo'limlar (yozish) | ✓ | | |
| Filiallar, bo'limlar (o'qish) | ✓ | ✓ | ✓ |
| A'zolar, takliflar | ✓ | | |
| Jamoa (`/team`) | | ✓ | |
| Vazifa yaratish | ✓ (adminlardan boshqa hammaga) | ✓ (o'z jamoasiga) | |
| Vazifalarni ko'rish | hammasi | o'ziniki, o'zi yaratgan, jamoasiniki | o'ziniki |

Vazifa holatlari: ijrochi `todo → in_progress → review` (va `in_progress → todo`); tekshiruvchi (admin/rahbar, ijrochi emas) `review → done` yoki `review → in_progress` (izoh bilan). Har vazifada `can.manage` va `can.advance` — UI tugmalari uchun tayyor.

## Endpointlar

### Auth

| Metod va yo'l | Kim | Tana | Javob |
| --- | --- | --- | --- |
| POST `/auth/register` | ochiq | `{name, email, password, organization_name}` | 201 `TokenResponse` (yangi korxona admini) |
| POST `/auth/login` | ochiq | form: `username` (email), `password` | `TokenResponse` |
| POST `/auth/refresh` | ochiq | `{refresh_token}` | `TokenResponse` (yangi juftlik) |
| POST `/auth/logout` | kirgan | - | `{msg}`; joriy sessiya darhol yopiladi |
| POST `/auth/logout-all` | kirgan | - | `{msg}`; barcha qurilmalar |
| GET `/auth/me` | kirgan | - | `MeResponse` |
| POST `/auth/switch-organization` | kirgan | `{organization_id}` | `MeResponse` |
| GET `/auth/sessions` | kirgan | - | `[Session]` faol sessiyalar |
| DELETE `/auth/sessions/{id}` | kirgan | - | `{msg}`; o'z sessiyasini yopish |
| POST `/auth/forgot-password` | ochiq | `{email, locale}` | `{msg}` (hisob borligini oshkor qilmaydi) |
| POST `/auth/reset-password` | token bilan | `{token, password, confirm}` | `{msg}`; barcha sessiyalar yopiladi |
| PATCH `/profile/` | kirgan | `{name}` | `UserShort` |
| POST `/profile/password` | kirgan | `{current, password, confirm}` | `{msg}`; boshqa sessiyalar yopiladi |

Parol qoidasi (frontend bilan bir xil): 8–128 belgi, kichik va katta harf, raqam.
Parol tiklash havolasi: `{FRONTEND_URL}/{locale}/reset-password?token=...`. Development rejimida token javobda ham qaytadi (`reset_token`).

```jsonc
// TokenResponse
{ "access_token": "eyJ...", "refresh_token": "eyJ...", "token_type": "bearer", "expires_in": 900 }
// MeResponse
{
  "user": { "id": 1, "name": "Aziza Karimova", "email": "admin@aiops.uz" },
  "organization": { "id": 1, "name": "AI Ops", "slug": "ai-ops", "role": "admin" },  // null: korxona yo'q
  "organizations": [{ "id": 1, "name": "AI Ops", "slug": "ai-ops", "role": "admin" }],
  "membership": { "branch_id": 1, "department_id": 2, "dept": "Savdo", "manager_id": 2, "manager_name": "Jasur Toshmatov" }  // null: korxona yo'q
}
// Session
{ "id": 7, "ip": "203.0.113.9", "device_type": "telefon", "os": "iOS", "browser": "Safari",
  "created_at": "...", "last_used_at": "...", "expires_at": "...", "current": true }
```

### Korxonalar, filiallar, bo'limlar

| Metod va yo'l | Kim | Tana | Javob |
| --- | --- | --- | --- |
| GET `/organizations/` | kirgan | - | `[{id, name, slug, role}]` mening korxonalarim |
| POST `/organizations/` | kirgan | `{name}` | 201 `{id, name, slug, is_active, created_at}`; yaratuvchi admin |
| GET `/organizations/current` | a'zo | - | joriy korxona |
| PUT `/organizations/current` | admin | `{name, ai_enabled?, email_notifications?}` | joriy korxona (`ai_enabled`, `email_notifications` bilan) |
| GET `/branches/?name=` | a'zo | - | `[{id, name, address, is_active, created_at}]` |
| POST `/branches/` | admin | `{name, address?}` | 201 filial |
| GET `/branches/{id}` | a'zo | - | filial |
| PUT `/branches/{id}` | admin | `{name, address, is_active}` | filial |
| DELETE `/branches/{id}` | admin | - | `{msg}` (`inUse` bo'lishi mumkin) |
| GET `/departments/?branch_id=` | a'zo | - | `[{id, name, branch_id, created_at}]` |
| POST `/departments/` | admin | `{name, branch_id?}` | 201 bo'lim |
| PUT `/departments/{id}` | admin | `{name, branch_id?}` | bo'lim |
| DELETE `/departments/{id}` | admin | - | `{msg}` |

### A'zolar va takliflar

| Metod va yo'l | Kim | Tana | Javob |
| --- | --- | --- | --- |
| GET `/members/?role=&is_active=&search=&page=&size=` | admin | - | `Page[Member]` |
| GET `/members/managers` | admin | - | `[Member]` faol rahbarlar (select uchun) |
| GET `/members/{user_id}` | admin | - | `Member` |
| PATCH `/members/{user_id}` | admin | `{role?, branch_id?, department_id?, manager_id?, is_active?}` | `Member` |
| DELETE `/members/{user_id}` | admin | - | `{msg}`; korxonadan chiqariladi (hisob o'chmaydi) |
| GET `/invitations/` | admin | - | kutilayotgan takliflar |
| POST `/invitations/` | admin | `{email, role?, branch_id?, department_id?, manager_id?, locale?}` | 201 `Invitation` |
| DELETE `/invitations/{id}` | admin | - | `{msg}` bekor qilish |
| GET `/invitations/preview?token=` | ochiq | - | `{organization_name, email, role, user_exists}` |
| POST `/invitations/accept` | ochiq | `{token, password, name?}` | `TokenResponse` (shu korxonaga kirgan holda) |

```jsonc
// Member — `id` foydalanuvchi id'si (vazifalardagi assignee_id bilan bir xil)
{ "id": 3, "membership_id": 3, "name": "Dilnoza Rahimova", "email": "employee@aiops.uz", "role": "employee",
  "branch_id": 1, "department_id": 2, "dept": "Savdo", "manager_id": 2, "is_active": true, "created_at": "..." }
```

Taklif havolasi: `{FRONTEND_URL}/{locale}/accept-invite?token=...`. Frontend sahifasi `preview` ni chaqiradi; `user_exists=false` bo'lsa ism va yangi parol, `true` bo'lsa mavjud parolni so'raydi va `accept` ga yuboradi. Development rejimida token `POST /invitations/` javobida ham qaytadi.

### Vazifalar, jamoa, panel

| Metod va yo'l | Kim | Tana | Javob |
| --- | --- | --- | --- |
| GET `/tasks/?status=&page=&size=` | a'zo | - | `Page[Task]` muddat bo'yicha |
| GET `/tasks/assignees` | a'zo | - | `[UserShort]` vazifa berish mumkin bo'lganlar |
| GET `/tasks/{id}` | a'zo | - | `Task` |
| POST `/tasks/` | admin, manager | `{title, description?, assignee_id, priority, due}` | 201 `Task` |
| PATCH `/tasks/{id}` | tekshiruvchi | `{title?, description?, assignee_id?, priority?, due?}` | `Task` |
| PATCH `/tasks/{id}/status` | rolga qarab | `{status, note?}` | `Task` |
| DELETE `/tasks/{id}` | tekshiruvchi | - | `{msg}` |
| GET `/team/` | manager | - | `[Member + {open, review, done}]` |
| GET `/dashboard/stats` | a'zo | - | `DashboardStats` |
| GET `/dashboard/analytics` | admin, manager | - | `Analytics` butun korxona bo'yicha |

```jsonc
// Task
{ "id": 1, "title": "Oylik savdo hisoboti", "description": "", "assignee_id": 3, "assignee_name": "Dilnoza Rahimova",
  "creator_id": 1, "creator_name": "Aziza Karimova", "status": "review", "priority": "medium", "due": "2026-12-06",
  "note": null, "created_at": "...", "updated_at": "...", "can": { "manage": true, "advance": ["done", "in_progress"] } }
// DashboardStats: sessions = korxonadagi faol sessiyalar, *_rate = bajarilganlar foizi (0-100)
{ "users": 4, "team_tasks": 2, "pending": 1, "late": 1, "my_tasks": 0, "done": 0, "done_week": 0,
  "sessions": 3, "team_rate": 50, "my_rate": 0 }
// Analytics
{ "totals": { "tasks": 4, "done": 1, "open": 3, "late": 1, "rate": 25 },
  "by_status": [{ "status": "todo", "count": 2 }],
  "by_dept": [{ "dept": "Savdo", "open": 3, "done": 1 }],
  "by_person": [{ "id": 3, "name": "Dilnoza Rahimova", "open": 2, "done": 1, "late": 1 }] }
```

### Hujjatlar va audit

| Metod va yo'l | Kim | Tana | Javob |
| --- | --- | --- | --- |
| GET `/documents/?category=&page=&size=` | a'zo | - | `Page[Document]` oxirgi o'zgarganlar birinchi |
| GET `/documents/{id}` | ko'ra oladigan | - | `Document` |
| POST `/documents/` | a'zo | `{title, category, description?, shared?}` | 201 `Document` |
| DELETE `/documents/{id}` | admin yoki egasi | - | `{msg}` |
| GET `/audit/?action=&page=&size=` | admin | - | `Page[Audit]` yangilari birinchi |

Ko'rinish: admin hammasini ko'radi; boshqalar umumiy (`shared=true`) va o'z hujjatlarini; rahbar qo'shimcha ravishda o'z jamoasi hujjatlarini. `category`: `contract`, `report`, `policy`, `other`.

Audit amallari: `user_create` (taklif), `user_update`, `user_delete`, `task_create`, `task_update`, `task_delete`, `doc_create`, `doc_delete`, `settings_update`, `profile_update`, `password_change`. Har bir yozuv faqat o'z korxonasida ko'rinadi.

```jsonc
// Document
{ "id": 1, "title": "Savdo shartnomasi namunasi", "category": "contract", "description": "", "owner_id": 1,
  "owner_name": "Aziza Karimova", "shared": true, "created_at": "...", "updated_at": "...", "can_delete": true }
// Audit
{ "id": 9, "actor_id": 1, "actor_name": "Aziza Karimova", "action": "settings_update", "target": "AI Ops", "created_at": "..." }
```

### Infratuzilma

| Yo'l | Vazifasi |
| --- | --- |
| GET `/health/live` | Jarayon tirik (Docker HEALTHCHECK) |
| GET `/health/ready` | Baza ulanishi bor (load balancer uchun); bo'lmasa 503 |

## Frontend ulanishi

Frontend (`ai-ops-platform`) BFF sifatida ishlaydi: brauzer faqat Next.js bilan gaplashadi, backend tokenlari brauzerga chiqmaydi.

1. Login, taklifni qabul qilish va parol tiklash Next.js route handler'lari orqali o'tadi. `access_token` va `refresh_token` imzolangan `aiops_session` httpOnly cookie ichida saqlanadi.
2. Access token tugashiga 60 soniya qolganda `proxy.ts` uni `/auth/refresh` orqali yangilaydi va cookie'ni almashtiradi. Bir vaqtdagi so'rovlar bitta refresh'ni bo'lishadi, shuning uchun backend'dagi qayta ishlatishni aniqlash ishga tushmaydi.
3. Maydonlar frontendda camelCase'ga, id'lar satrga aylantiriladi (`assignee_id` → `assigneeId`, `is_active` → `active`).
4. Frontendda "foydalanuvchi qo'shish" `POST /invitations/` ni chaqiradi; admin kutilayotgan takliflarni ko'radi va bekor qiladi.
5. Frontend o'zi `X-Forwarded-For` yubormaydi, faqat `FRONTEND_TRUST_PROXY=true` bo'lsa (oldida nginx turganda) mijoz IP'sini uzatadi. Aks holda backend barcha foydalanuvchilarni bitta IP sifatida ko'radi va login limiti umumiy bo'ladi.
6. Bildirishnomalar alohida jadvalda emas: frontend ularni vazifalar holatidan yig'adi (yangi vazifa, qaytarildi, tasdiqlandi, muddat yaqin, kechikdi, tasdiq kutilmoqda).
