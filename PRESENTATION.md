# Cloud Nexus Website — Presentation Guide

A simple guide to understand and present the Cloud Nexus website project.  
**Reading time:** about 10–15 minutes.

---

## Website Overview

### What is this website?

Cloud Nexus is the **official company website** for Cloud Nexus Technologies — a software and IT services company based in India. It is a marketing site that shows what the company does, plus a hidden **admin panel** where staff manage blogs, jobs, and contact messages.

Think of it as two parts in one project:

1. **Public website** — for visitors, clients, and job seekers  
2. **Admin panel** — for company staff to update content

### What problem does it solve?

| Problem | How the website helps |
|---------|------------------------|
| Clients need to know what Cloud Nexus offers | Service and industry pages explain products clearly |
| People want to contact the company | Contact and free consultation pages |
| Job seekers look for openings | Career pages with apply forms |
| Company needs to share news | Blog section |
| Visitors have quick questions | AI chatbot answers from company knowledge |
| Staff need to update content without coding | Admin dashboard for blogs, jobs, and messages |

### Who will use it?

| User | What they do |
|------|----------------|
| **Potential clients** | Browse services, read case studies, book consultation |
| **Job seekers** | View jobs and submit applications with resume |
| **Blog readers** | Read company articles and updates |
| **General visitors** | Learn about the company, use chatbot, contact support |
| **Admin staff** | Log in, manage blogs, jobs, applications, and contacts |

---

## Technology Used

Below is each major technology in plain English.

### Frontend (what users see in the browser)

- **Next.js** — A React framework that builds fast web pages. It handles routing (which page to show) and can pre-build pages for speed.
- **React** — A JavaScript library for building user interfaces from reusable pieces called components.
- **TypeScript** — JavaScript with types. It helps catch mistakes before the app runs.
- **Tailwind CSS** — A styling system using utility classes to design pages quickly.
- **Framer Motion** — Adds smooth animations (fade, slide) to pages and the chatbot.
- **Axios** — A tool that sends HTTP requests from the frontend to the backend API.

### Backend (server that handles data)

- **Node.js** — Runs JavaScript on the server (not in the browser).
- **Express** — A simple web framework for building REST APIs (URLs that return JSON data).
- **Prisma** — Talks to the database using easy-to-read code instead of raw SQL.
- **PostgreSQL** — The main database. It stores users, blogs, jobs, applications, and contact messages.
- **JWT (JSON Web Token)** — A secure token passed after login so the server knows who you are.
- **Nodemailer** — Sends admin login OTP codes by email (two-factor authentication).

### Chatbot (AI assistant)

- **Python** — Programming language used for the chatbot service.
- **FastAPI** — A modern Python web framework that exposes the chatbot as an API.
- **LangGraph** — Orchestrates the chatbot steps: classify question → search knowledge → generate answer.
- **FAISS + BM25** — Search systems that find relevant company documents for each question.
- **Groq / LLM** — The AI model that writes human-like answers.

### DevOps (how everything runs together)

- **Docker** — Packages each service (frontend, API, database, chatbot) into containers so they start with one command.
- **Docker Compose** — Runs all containers together with shared networking.
- **GitHub Actions** — Automated checks when code is pushed (build, test, security scan).

---

## Project Folder Structure

```
cn-website/
├── CN-Web-Frontend/          # Website users see
├── CN-Web-Backend/           # API + database logic
├── Cloud Nexus - Chatbot/    # AI chatbot service
├── docker-compose.yml        # Starts all services
├── start.ps1                 # One-click start (Windows)
├── start-local.ps1           # Fast start (chatbot uses local Python venv)
├── .env                      # Secret keys and URLs (not committed to git)
└── PRESENTATION.md           # This file
```

### CN-Web-Frontend/

| Folder / file | Why it exists | What is inside |
|---------------|---------------|----------------|
| `app/` | All pages and routes | `(main)/` = public site, `(admin)/` = admin panel |
| `app/(main)/` | Public marketing pages | Home, services, company, industry, resources |
| `app/(admin)/admin/` | Staff-only pages | Login, dashboard, blogs, jobs, applications |
| `components/` | Reusable UI pieces | Navbar, footer, chatbot, homepage sections |
| `components/sections/` | Large page blocks | Hero, testimonials, FAQs, service templates |
| `components/ui/` | Small UI building blocks | Buttons, inputs, cards |
| `lib/api/` | Talks to backend | Axios setup, API endpoints, service functions |
| `lib/i18n/` | Multiple languages | English, Hindi, French, Spanish, Chinese |
| `public/` | Static files | Logos, images, client icons |
| `next.config.mjs` | Next.js settings | Security headers, API rewrites, build options |
| `Dockerfile` | Production container | Builds and runs the website |

**Important connection:** Pages in `app/` use components from `components/` and call APIs through `lib/api/`.

### CN-Web-Backend/

| Folder / file | Why it exists | What is inside |
|---------------|---------------|----------------|
| `src/app.ts` | Builds the Express app | Wires middleware and routes |
| `src/routes/` | One file per feature | auth, blogs, admin, contacts, applications |
| `src/middleware/` | Shared checks | Login verification, error handling, rate limit |
| `src/lib/` | Helpers | Database client, email sender, logger |
| `prisma/schema.prisma` | Database design | Tables: User, BlogPost, JobPosting, etc. |
| `prisma/migrations/` | Database change history | SQL scripts applied on deploy |
| `Dockerfile` | Production container | Runs migrations then starts API |

**Important connection:** Routes receive HTTP requests → use Prisma → read/write PostgreSQL → return JSON.

### Cloud Nexus - Chatbot/

| Folder / file | Why it exists | What is inside |
|---------------|---------------|----------------|
| `backend/` | FastAPI service | `/chat`, `/health`, `/ingest`, `/stats` endpoints |
| `agents/` | AI pipeline steps | Router, retrieval, response generator |
| `vector_store/` | Document search | FAISS index, BM25 keyword search |
| `data/` | Company knowledge | Team info, HR policy, website content (JSON) |
| `faiss_db/` | Saved search index | Pre-built vector database files |
| `requirements.txt` | Python packages | For local development |
| `requirements-docker.txt` | Slim package list | For Docker (faster build) |
| `Dockerfile` | Production container | Runs uvicorn on port 8000 |

**Important connection:** User question → LangGraph agents → search `faiss_db` → Groq LLM → answer returned to frontend widget.

---

## Frontend Flow

What happens when someone opens the website:

1. **User opens the website** — They type the URL (e.g. `http://localhost:3000`) in the browser.
2. **Next.js server responds** — It sends the built HTML and JavaScript for the page.
3. **Root layout loads** — Sets theme (dark/light), language, and smooth scrolling.
4. **Main layout loads** — Adds navbar, footer, chatbot button, and WhatsApp button on public pages.
5. **Router picks the page** — The URL path decides which page file to show (e.g. `/resources/blog` → blog list page).
6. **Page components render** — React builds the visible UI (text, images, buttons).
7. **User interacts** — Clicks a link, submits a form, or opens the chatbot.
8. **If data is needed** — Frontend sends an API request to the backend (or chatbot).
9. **Server processes request** — Backend reads/writes database; chatbot searches knowledge and asks AI.
10. **Response returns** — JSON data or chat reply comes back to the browser.
11. **UI updates** — React shows new content (blog list, success message, bot reply) without full page reload.

---

## Page-by-Page Explanation

There are **175+ pages**. Most service and industry pages share the same layout with different text. Below is a grouped explanation.

### Public pages (`/` — main website)

#### Home — `/`

| | |
|---|---|
| **Purpose** | First impression; show services, clients, and trust |
| **User sees** | Hero banner, service cards, case studies, testimonials, FAQs |
| **Background** | Mostly static content; optional splash video on first visit |
| **API calls** | None on load |

#### Our Work — `/our-work`

| | |
|---|---|
| **Purpose** | Show portfolio and past projects |
| **User sees** | Project cards with descriptions |
| **Background** | Content from local `data.ts` file |
| **API calls** | None |

#### Company section — `/company/*`

| Page | Purpose |
|------|---------|
| `/company` | Company hub |
| `/company/about-us` | Company story and mission |
| `/company/team` | Team members |
| `/company/overview` | High-level company info |
| `/company/infrastructure` | Office and tech setup |
| `/company/life-at-cloud-nexus` | Culture and workplace |
| `/company/career-benefits` | Employee benefits |
| `/company/events` | Company events |
| `/company/process-methodology` | How projects are delivered |

**Background:** Static content + animations. **No API** on page load.

#### Services — `/services` and `/services/*` (~129 pages)

| | |
|---|---|
| **Purpose** | SEO and sales — each page explains one service (e.g. mobile apps, cloud, AI) |
| **User sees** | Hero, service offerings, process steps, tech stack, why choose us, contact CTA |
| **Background** | Each page has a `data.ts` file with text; shared section components render it |
| **API calls** | None |

**Example URLs:** `/services/mobile-app-development`, `/services/ai-ml-data-science/generative-ai`

#### Industry — `/industry` and `/industry/*` (16 pages)

| | |
|---|---|
| **Purpose** | Show solutions for specific industries (healthcare, fintech, e-commerce, etc.) |
| **User sees** | Industry hero, solutions, case studies, expertise sections |
| **Background** | Static `data.ts` per industry |
| **API calls** | None |

#### Resources — `/resources/*`

| Page | Purpose | API used |
|------|---------|----------|
| `/resources` | Hub linking to support, blog, career, contact | None |
| `/resources/blog` | List published blog posts | `GET /blogs` |
| `/resources/blog/[slug]` | Single blog article | `GET /blogs/:slug` |
| `/resources/career` | Job listings | `GET /job-listings` |
| `/resources/career/[slug]` | Job detail + apply form | `GET /job-listings/:slug`, `POST /applications` |
| `/resources/contact` | Contact form | `POST /contacts` |
| `/resources/support` | Support form and FAQs | `POST /contacts` |
| `/resources/free-consultation` | Book consultation (Calendly embed) | None (external Calendly) |

### Admin pages (`/admin/*` — staff only)

| Page | Purpose | API used |
|------|---------|----------|
| `/admin/login` | Admin login + email OTP | `POST /auth/admin/login`, `POST /auth/admin/verify-2fa` |
| `/admin/signup` | Create admin account | `POST /auth/admin/signup`, verify 2FA |
| `/admin` | Dashboard with counts | Admin stats from multiple endpoints |
| `/admin/blogs` | Manage blog posts | `GET/POST/PUT/DELETE /admin/blogs` |
| `/admin/blogs/new` | Create blog | `POST /admin/blogs`, image upload |
| `/admin/jobs` | Manage job postings | CRUD on `/admin/job-postings` |
| `/admin/applications` | Review job applications | `GET /admin/applications`, approve/delete |
| `/admin/contacts` | View contact submissions | `GET /admin/contacts` |

---

## Component Explanation

Important reusable components:

### Layout and navigation

| Component | Why it exists | What it shows | Children used |
|-----------|---------------|---------------|---------------|
| **Navbar** | Main navigation on every public page | Logo, menus (Services, Industry, Resources, Company), theme toggle, language switcher | `LanguageSwitcher`, dropdown menus |
| **Footer** | Links and contact info at bottom | Company links, social, copyright | Link columns |
| **ScrollToTop** | UX helper | Button to scroll back to top | — |
| **LazyWidgets** | Load heavy widgets later for speed | Chatbot + WhatsApp (client-only) | `ChatbotWidget`, `WhatsAppButton` |

### Homepage sections

| Component | Purpose | Key content |
|-----------|---------|-------------|
| **HeroSection** | Main banner | Headline, 3D animation (Spline), call-to-action buttons |
| **BuildScaleThrive** | Service categories | Carousel of service cards |
| **CaseStudies** | Social proof | Past project highlights |
| **WhyCloudNexus** | Value proposition | Why choose the company |
| **TechStack** | Technology logos | Tools and platforms used |
| **Testimonials** | Client quotes | Reviews from clients |
| **FAQs** | Common questions | Accordion Q&A |
| **FreeConsultation** | Lead generation | CTA to consultation page |

### Chatbot

| | |
|---|---|
| **Component** | `ChatbotWidget` |
| **Why** | Lets visitors ask questions about Cloud Nexus 24/7 |
| **Props** | None (reads env var for API URL) |
| **Displays** | Floating chat button, message list, input box, suggestion chips |
| **API** | `POST {CHATBOT_URL}/chat` with `{ query: "user message" }` |
| **Response used** | Shows `response` text; optionally appends `sources` |

### Admin

| Component | Purpose |
|-----------|---------|
| **AdminAuthProvider** | Checks if admin is logged in; redirects to login if not |
| **blog-form.tsx** | Create/edit blog with cover image upload |
| **job-form.tsx** | Create/edit job postings |

---

## Routing

**Routing** means: the URL path decides which page file loads.

### How it works

Next.js uses **file-based routing**. Folder structure in `app/` maps directly to URLs:

```
app/(main)/page.tsx           →  /
app/(main)/company/page.tsx   →  /company
app/(admin)/admin/page.tsx    →  /admin
```

Folders in parentheses like `(main)` and `(admin)` are **route groups** — they organize code but **do not appear in the URL**.

### Main public routes

| URL | Page |
|-----|------|
| `/` | Home |
| `/services/*` | Service pages |
| `/industry/*` | Industry pages |
| `/company/*` | Company pages |
| `/resources/*` | Blog, career, contact, support |
| `/our-work` | Portfolio |

### Admin routes (protected)

| URL | Page |
|-----|------|
| `/admin/login` | Login (public) |
| `/admin/signup` | Signup (public) |
| `/admin` | Dashboard (protected) |
| `/admin/blogs` | Blog management (protected) |
| `/admin/jobs` | Job management (protected) |
| `/admin/applications` | Applications (protected) |
| `/admin/contacts` | Contacts (protected) |

### Protected routes

Admin pages (except login and signup) require:

1. Valid JWT token stored in browser `localStorage` as `admin_token`
2. Successful 2FA verification (email OTP)

If not logged in → user is redirected to `/admin/login`.

---

## API Flow

### Contact form

```
Contact Page
    ↓
User fills form and clicks Submit
    ↓
POST /contacts  { name, email, message, ... }
    ↓
Backend saves to ContactInquiry table (PostgreSQL)
    ↓
Success message shown on page
```

### Blog list

```
Blog Page
    ↓
GET /blogs
    ↓
Backend returns published posts from database
    ↓
Frontend displays cards with title, excerpt, image
```

### Job application

```
Career Job Page
    ↓
User fills form + uploads resume
    ↓
POST /applications  (multipart form data)
    ↓
Backend saves application + resume file to uploads/
    ↓
Success confirmation shown
```

### Admin login (with 2FA)

```
Admin Login Page
    ↓
POST /auth/admin/login  { email, password }
    ↓
Backend checks password, sends OTP email
    ↓
User enters OTP code
    ↓
POST /auth/admin/verify-2fa  { challengeId, code }
    ↓
Backend returns JWT token
    ↓
Frontend stores admin_token in localStorage
    ↓
Admin Dashboard opens
```

### Chatbot

```
User opens chat widget, types question
    ↓
POST http://chatbot:8000/chat  { query: "..." }
    ↓
LangGraph: classify → search company docs → generate answer
    ↓
{ response: "...", sources: "..." }
    ↓
Bot message appears in chat window
```

---

## State Management

**State** = data the app remembers while you use it.

| Where | What is stored | When UI updates |
|-------|----------------|-----------------|
| **React `useState`** | Form inputs, chat messages, open/closed menus | Immediately when user types or clicks |
| **React Context (`I18nProvider`)** | Selected language | When user changes language in navbar |
| **React Context (`ThemeProvider`)** | Dark or light mode | When user toggles theme |
| **React Context (`AdminAuthProvider`)** | Logged-in admin user | After login or logout |
| **localStorage** | `admin_token`, language preference | Persists after browser refresh |
| **Server / database** | Blogs, jobs, contacts, applications | When admin or public API reads/writes |

There is no Redux or global store — the project uses React Context and local component state, which is enough for this site.

---

## User Journey

### Journey 1: Visitor contacts the company

1. Opens `cloudnexus.in` (or localhost)
2. Reads homepage and clicks **Resources → Contact Us**
3. Fills name, email, project details
4. Clicks Submit → data saved via API
5. Sees thank-you / success message
6. Admin later sees the message in `/admin/contacts`

### Journey 2: Job seeker applies

1. Goes to **Resources → Career**
2. Browses job list (from API)
3. Opens a job detail page
4. Fills application form and uploads resume
5. Submits → stored in database
6. Admin reviews at `/admin/applications`

### Journey 3: Visitor uses chatbot

1. Browsing any public page
2. Clicks chat icon (bottom-right)
3. Types a question or picks a suggestion chip
4. Chatbot searches company knowledge and replies
5. User can continue conversation or reset chat

### Journey 4: Admin publishes a blog

1. Goes to `/admin/login`, enters email + password
2. Receives OTP by email, enters code
3. Lands on dashboard
4. Opens **Blogs → New**, writes article, uploads cover image
5. Saves → post stored in database
6. Public blog page shows new post via `GET /blogs`

---

## Important Features

| Feature | Simple explanation |
|---------|-------------------|
| **Multi-language** | Site text can switch between English, Hindi, French, Spanish, Chinese |
| **Dark / light mode** | User picks theme; preference is remembered |
| **Chatbot** | AI assistant answers questions using company documents |
| **WhatsApp button** | Quick link to chat on WhatsApp |
| **Blog** | Company news and articles managed by admin |
| **Career / jobs** | List jobs and accept applications with resume upload |
| **Contact & support forms** | Visitors send messages stored for admin |
| **Free consultation** | Calendly booking for sales calls |
| **Admin login** | Staff-only area with email + password + OTP |
| **Admin signup** | New admin account creation (with 2FA) |
| **Admin dashboard** | Overview of blogs, jobs, applications, contacts |
| **Docker one-command start** | `start.ps1` or `docker compose up` runs everything |
| **SEO pages** | 100+ service/industry pages for search engines |

**Note:** There is no public user login or profile page for visitors — only admin login exists today.

---

## Overall Working

**Story version:**

Imagine Cloud Nexus as a **four-room office**:

1. **Front desk (Frontend)** — The beautiful website visitors see. It shows pages, forms, and the chatbot button.

2. **Records office (Backend API)** — When someone submits a form or admin logs in, this room receives the request, checks rules, and updates files.

3. **Filing cabinet (PostgreSQL)** — All blogs, jobs, applications, and contacts are stored here safely.

4. **Expert assistant (Chatbot)** — A separate AI room. When someone asks the chatbot a question, it searches company documents and writes an answer using Groq AI.

When you run `start.ps1` or Docker Compose, all four rooms open at once. A visitor opens the website in Chrome. Next.js sends the homepage. They click Contact, fill the form — the frontend sends data to the API, the API saves it in PostgreSQL. They open the chatbot — the question goes directly to the Python service, which searches FAISS and replies. Meanwhile, an admin logs in with email and OTP, opens the dashboard, and approves a job application.

Everything is connected but each part has one clear job — that is the whole design.

```
┌─────────────┐     ┌─────────────┐     ┌──────────────┐
│  Frontend   │────►│   Backend   │────►│  PostgreSQL  │
│  :3000      │     │   API :4000 │     │  (database)  │
└─────────────┘     └─────────────┘     └──────────────┘
       │
       └────────────►┌─────────────┐
                     │  Chatbot    │
                     │  :8000      │
                     └─────────────┘
```

---

## How to Explain in Presentation

Use these as speaking notes. Say them in your own words — they should sound natural.

### Opening — What is this project?

> "This is the Cloud Nexus company website. It's not just a brochure site — it has a full admin panel, a job application system, a blog, and an AI chatbot. We built it as four services: the Next.js frontend, a Node API with PostgreSQL, a Python chatbot, and Docker to run everything with one command."

### Technology stack

> "The frontend uses Next.js and React with TypeScript — that's what users see in the browser. The backend is Node.js with Express and Prisma talking to PostgreSQL. The chatbot is Python with FastAPI and LangGraph for AI answers. Docker Compose ties it all together for local and deployment use."

### Folder structure

> "We split the repo into three main folders: CN-Web-Frontend for pages and components, CN-Web-Backend for APIs and database, and Cloud Nexus Chatbot for AI. The root has docker-compose and start scripts so anyone can run the full stack quickly."

### How a page loads

> "When you open the site, Next.js serves the page. The main layout adds the navbar, footer, and chatbot. If the page needs live data — like the blog list — React calls our API, gets JSON back, and updates the screen. Static pages like services load from local data files for speed."

### Chatbot

> "The chatbot is a separate Python service. User questions go to FastAPI, then through a LangGraph pipeline: first we classify the question, then we search company documents with hybrid search, then Groq generates an answer. The widget on every page talks to port 8000."

### Admin panel

> "Admins log in with email, password, and a one-time code sent by email — that's two-factor auth. Once in, they manage blogs, job posts, applications, and contact messages. All of that goes through protected API routes that check the JWT token."

### Docker and running locally

> "We dockerized the project so you run start.ps1 or docker compose up and get database, API, frontend, and optionally chatbot. For faster dev, start-local.ps1 runs the chatbot from a Python venv instead of rebuilding a huge Docker image."

### Closing — Why this architecture?

> "We separated frontend, API, database, and chatbot so each part can scale and deploy independently. The public site stays fast with static and cached content, while dynamic features like blog and chatbot use dedicated services. That's our Cloud Nexus web platform."

---

## Quick Reference

| Service | URL (local) | Role |
|---------|-------------|------|
| Website | http://localhost:3000 | Public + admin UI |
| API | http://localhost:4000 | Data and auth |
| Chatbot | http://localhost:8000 | AI answers |
| Database | Internal (port 5432) | Data storage |

| Start command | When to use |
|-----------------|-------------|
| `.\start-local.ps1` | Fast daily dev (venv chatbot) |
| `.\start.ps1` | Full Docker stack |
| `docker compose up -d` | Start without rebuild (after first build) |

---

*Document created for Cloud Nexus team presentations. Update when major features change.*
