# Event Ticket Booking System — Frontend

The frontend is a React, TypeScript, and Vite application. It calls the FastAPI
backend; it does not include fixture data or simulate successful API requests.

## Requirements

- Node.js 20.19+ or 22.12+
- npm
- The FastAPI backend running locally for authenticated and event data features

## Local development

From this directory:

```powershell
npm install
Copy-Item .env.example .env.local
npm run dev
```

By default, Vite proxies `/api` requests to `http://localhost:8000`. Start the
backend on that address, or set `VITE_API_BASE_URL` in `.env.local` to another
backend API base URL (for example, `http://localhost:8000/api`). The
`.env.example` contains a local-safe default and no credentials.

## Validation

```powershell
npm test
npm run build
npm run lint
```

The application stores its short-lived JWT access token in browser
`sessionStorage`; signing out removes it. No payment processing is included.

## Current pages

- Events and event details, including event search and booking
- Account registration and sign-in
- My bookings and eligible booking cancellation
- Admin event creation and management
