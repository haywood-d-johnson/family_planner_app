# Family Lists — Implementation Plan

A small, Notion-style shared-lists app for a household. Stack: **Next.js** (frontend) · **FastAPI** (backend) · **Postgres** (data) · **native FastAPI websockets** (live sync). Guiding principle: *minimal fuss, and every phase ends with something that actually runs.*

---

## Guiding principles

- **Always shippable.** Each phase below leaves you with a working app, not a half-built layer. You can stop at any phase and still have something usable.
- **REST for writes, websocket for broadcast.** Mutations go over normal HTTP endpoints (easy to test, easy to auth). The socket only carries "here's what changed" messages outward. Don't route mutations through the socket.
- **No premature layers.** No `services/`, `repositories/`, or split `models/` package until a file genuinely hurts to scroll. Routers call the DB session directly.
- **Defer the hard version.** In-memory broadcast, `create_all` instead of migrations, single instance. Each has a clean upgrade path noted below, but none is a day-one concern.

---

## Recommended decisions (flagged so you can override)

| Decision | Recommendation | Why / alternative |
|---|---|---|
| **Database + Auth** | Supabase (hosted Postgres + Auth) | Free tier, gives you auth for basically free; FastAPI verifies the Supabase JWT. Alt: plain Postgres + roll-your-own JWT if you want zero external deps. |
| **Backend hosting** | Railway or Fly.io | One-command deploy, managed Postgres if you skip Supabase, and both support long-lived websockets. |
| **Frontend hosting** | Vercel | Native Next.js target. Note: Vercel serverless can't hold the websocket — the socket connects to your FastAPI host, not Vercel. |
| **Local DB** | Docker Postgres (or point at Supabase dev project) | `docker compose up` and forget about it. |
| **Migrations** | Skip until schema stabilizes | Use `SQLModel.metadata.create_all` while iterating; bring in Alembic once you have data worth keeping. |

If any of these are wrong for you (e.g. you'd rather not touch Supabase), the only phase that really changes is Phase 2.

---

## Repo layout (monorepo)

```
family-lists/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py            # app creation, router + /ws mounting, CORS
│   │   ├── config.py          # Settings (pydantic-settings, reads .env)
│   │   ├── database.py        # engine + get_session()
│   │   ├── models.py          # all SQLModel tables
│   │   ├── deps.py            # get_session, current_user, require_household_member
│   │   ├── realtime.py        # the Hub / connection manager
│   │   └── routers/
│   │       ├── households.py
│   │       ├── lists.py
│   │       └── items.py
│   ├── tests/
│   ├── .env / .env.example
│   └── requirements.txt
├── frontend/                  # Next.js app (App Router)
│   ├── app/
│   ├── lib/
│   │   ├── api.ts             # REST client
│   │   └── useHouseholdSocket.ts   # websocket hook
│   └── components/
├── docker-compose.yml         # local Postgres
└── README.md
```

---

## Phase 0 — Scaffolding *(a couple hours)*

Goal: a "hello world" that proves the two halves talk to each other.

1. Create the monorepo and both sub-projects (`npx create-next-app`, and a `backend/` venv with FastAPI + SQLModel + uvicorn).
2. `docker-compose.yml` with a Postgres service; confirm you can connect.
3. `config.py` reads `DATABASE_URL` etc. from `.env`.
4. `main.py`: a `GET /health` endpoint returning `{"ok": true}`, plus CORS middleware allowing `http://localhost:3000`.
5. A Next.js page that fetches `/health` and renders the result.

**Done when:** the Next.js page shows the health response from FastAPI. CORS is configured (this bites everyone once — get it out of the way now).

---

## Phase 1 — Data + CRUD, single-user, no realtime *(the core)*

Goal: you can create lists and items and they persist. No auth, no sockets yet — just make the data model real.

1. `models.py`: `Household`, `User`, `HouseholdMember`, `List`, `ListItem` as SQLModel tables (schema below).
2. `database.py`: engine + `get_session()` dependency; call `SQLModel.metadata.create_all` on startup for now.
3. `deps.py`: `get_session`.
4. Routers, one per noun:
   - `households.py` — create/list households.
   - `lists.py` — CRUD lists within a household.
   - `items.py` — CRUD items within a list; toggle `checked`.
5. Verify against the auto-generated Swagger UI at `/docs` (free with FastAPI — no need to write a client yet).
6. Frontend: render one household's lists, add/check/delete items via REST with optimistic updates.

**Done when:** you can add "milk" to a grocery list in the browser, refresh, and it's still there.

---

## Phase 2 — Auth + household scoping *(the boundary)*

Goal: your family logs in and only sees your household's stuff.

1. Wire up auth (Supabase Auth recommended): frontend gets a JWT on login.
2. `deps.py`: `current_user` (decode/verify the JWT) and — the important one — `require_household_member(household_id, user)`, which 403s if the user isn't in that household.
3. Make **every** list/item route depend on `require_household_member`. This is your entire authorization model, enforced in one place.
4. Scope all queries by `household_id` so nothing leaks across families.
5. Frontend: login screen, store the token, send it as a `Bearer` header on every request; a simple household picker (most families will only have one).

**Done when:** two different accounts see two different sets of lists, and account A gets a 403 poking at account B's list ID.

---

## Phase 3 — Realtime *(the fun part)*

Goal: a change on one device appears on another with no refresh.

1. `realtime.py`: the `Hub` — a `dict[household_id, set[WebSocket]]` with `join` / `leave` / `broadcast`.
2. `main.py`: a `@app.websocket("/ws/{household_id}")` endpoint that authenticates the socket (pass the JWT as a query param or first message — sockets don't carry your `Authorization` header automatically), checks household membership, then joins the hub.
3. After each successful mutation in the routers, call `await hub.broadcast(household_id, {"type": "...", "payload": {...}})`.
4. Frontend `useHouseholdSocket.ts`: opens the socket, applies incoming events to local state, and reconnects on drop (exponential backoff, re-subscribe on reopen).

**The echo gotcha — plan for it now:** the device that made the change will also receive its own broadcast back. If you naively append, you'll get duplicates. Two clean fixes: (a) generate item IDs client-side (UUID) so an incoming event you already have is a no-op upsert, or (b) tag each mutation with the originating client's connection ID and ignore your own echoes. Option (a) is simpler and also makes optimistic updates reconcile cleanly — recommended.

**Done when:** two browser tabs, side by side — typing in one makes the item appear in the other within a second.

---

## Phase 4 — Polish + deploy

- **Ordering / drag-drop:** use the `position` integers (start with gaps of 10) so reordering doesn't renumber everything.
- **Resilience:** loading and error states, a "reconnecting…" indicator when the socket is down, and confirm optimistic updates roll back on a failed write.
- **Tests:** a handful of `pytest` tests on the routers (create list → add item → toggle → membership 403). This is your regression safety net.
- **Deploy:** backend to Railway/Fly (make sure the websocket route works through their proxy — both support it), frontend to Vercel, DB on Supabase or the host's managed Postgres. Set production CORS + the real websocket URL via env.

**Single-process caveat (revisited):** the in-memory `Hub` only works with one backend instance. Deploy with **one** worker/instance to start — totally fine for a family. When you eventually want more, swap the in-process broadcast for Postgres `LISTEN/NOTIFY` or Redis pub/sub; the router and frontend code don't change, only `realtime.py`.

---

## Schema reference

```
households
  id          uuid pk
  name        text
  created_at  timestamptz

users
  id            uuid pk
  email         text unique
  display_name  text

household_members
  household_id  uuid fk -> households
  user_id       uuid fk -> users
  (pk: household_id + user_id)

lists
  id            uuid pk
  household_id  uuid fk -> households   -- sharing boundary AND realtime room key
  title         text
  position      int
  created_at    timestamptz

list_items
  id          uuid pk (client-generated UUID — see Phase 3 echo note)
  list_id     uuid fk -> lists
  text        text
  checked     bool default false
  position    int
  created_at  timestamptz
  updated_at  timestamptz
```

---

## Known gotchas checklist

- **CORS** — configure in Phase 0, not when it breaks in the browser.
- **Websocket auth** — the socket can't send your `Authorization` header; pass the token explicitly and verify on connect.
- **Self-echo dedup** — client-generated UUIDs make incoming broadcasts idempotent.
- **Single instance only** — in-memory hub; deploy one worker until you add Redis/NOTIFY.
- **Vercel can't hold the socket** — the socket lives on your FastAPI host, not the Next.js serverless deploy.
- **Migrations later** — `create_all` now; Alembic once the schema settles and you have real data.

---

## Suggested build order (TL;DR)

Phase 0 (talk to each other) → Phase 1 (data is real) → Phase 2 (auth + scoping) → Phase 3 (live sync) → Phase 4 (polish + ship). Each is independently shippable; stop whenever it's good enough.