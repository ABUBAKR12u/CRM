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
  "organizations": [{ "id": 1, "name": "AI Ops", "slug": "ai-ops", "role": "admin" }]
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
| PUT `/organizations/current` | admin | `{name}` | joriy korxona |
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

Taklif havolasi: `{FRONTEND_URL}/{locale}/accept-invite?token=...` — **frontendda bu sahifa hali yo'q**, qo'shish kerak: `preview` ni chaqiradi; `user_exists=false` bo'lsa ism + yangi parol, `true` bo'lsa mavjud parol so'raydi va `accept` ga yuboradi. Development rejimida token `POST /invitations/` javobida ham qaytadi.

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
| GET `/dashboard/stats` | a'zo | - | `{users, team_tasks, pending, late, my_tasks, done}` |

```jsonc
// Task
{ "id": 1, "title": "Oylik savdo hisoboti", "description": "", "assignee_id": 3, "assignee_name": "Dilnoza Rahimova",
  "creator_id": 1, "creator_name": "Aziza Karimova", "status": "review", "priority": "medium", "due": "2026-12-06",
  "note": null, "created_at": "...", "updated_at": "...", "can": { "manage": true, "advance": ["done", "in_progress"] } }
```

### Infratuzilma

| Yo'l | Vazifasi |
| --- | --- |
| GET `/health/live` | Jarayon tirik (Docker HEALTHCHECK) |
| GET `/health/ready` | Baza ulanishi bor (load balancer uchun); bo'lmasa 503 |

## Frontend uchun o'tish eslatmalari

Hozirgi frontend (`src/lib/data/service.ts`) mock ombordan ishlaydi. Backendga ulanishda:

1. `src/lib/auth/session.ts`: login'da `POST /api/v1/auth/login` ga email/parol yuboriladi; `access_token` va `refresh_token` httpOnly cookie'da saqlanadi (brauzer JS'iga bermang).
2. `service.ts`/`sections.ts` funksiyalari imzosini saqlab, ichida tegishli endpointni chaqiradi. Maydonlar: `assigneeId` → `assignee_id`, `managerId` → `manager_id`, `active` → `is_active`, `updatedAt` → `updated_at`.
3. Foydalanuvchi yaratish (`POST /api/users`) endi taklif orqali: `POST /invitations/`.
4. Rol va joriy korxona `GET /auth/me` dan olinadi; `proxy.ts` dagi bo'lim himoyasi `organization.role` bo'yicha ishlaydi.
5. Hujjatlar, audit, sozlamalar, AI chat va bildirishnomalar hali backendda yo'q (keyingi bosqich).
