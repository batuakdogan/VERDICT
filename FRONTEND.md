# Local product demo

Start Django and PostgreSQL using the [README](README.md). Leave REVIEW_LIVE=false. Use Node 22 with npm and the default Django port 8000.

```sh
cd frontend
npm ci
npm run check
npm run build
npm start
```

Open [VERDICT](http://127.0.0.1:3000). For development use `npm run dev` instead of building and starting. Both servers bind to loopback. The Next.js App Router renders the shell with locally served Newsreader, IBM Plex Mono, Geist, Tailwind, Lucide and an adapted shadcn/ui button. Hash navigation preserves the active guest workspace. The charts are accessible labeled HTML bars.

## Interview walkthrough

1. Try payment limits of 30, 45 and 60 days on the landing page. Return to 30 and choose **Explore a contract**. Select the second payment quotation to find the first-invoice exception. Select a highlighted paragraph to return to its finding. On phones switch between Source and Findings. The TXT samples have paragraph locations but no physical page numbers.
2. In **Playbooks**, change the SaaS payment maximum from 30 to 60 days. The 45-day term becomes compliant using the same verified facts. Recalculation creates a child review with zero generation attempts. The change belongs to this contract, leaving the Playground presets intact.
3. Open the updated finding, choose **Correct**, explain why the exception merits review and nominate the correction from **Review History**. The original stays intact. The candidate awaits human verification.
4. In **Evaluations**, open Improved to compare insurance and jurisdiction errors. Under Unchanged, inspect the exclusion and inferred consent examples where safeguards can hide raw errors. Expand Metrics for scoring definitions. The client reads the [saved comparison](benchmarks/standard-gemini-v1-v2.json) at build time. Rebuild after replacing it. Labels are provisional.
5. In **Playground**, inspect the saved Gemini comparison. Editing the text removes the saved result unless the exact example and standard policy match. Offline submission runs local rules and cannot measure prompt quality. Live requests require server configuration and consent. Only use fictional text.

## Session and API boundaries

Next proxies same-origin requests to Django. The browser receives an HTTP-only guest cookie and sends the CSRF token on POST. Server credentials stay out of Next. An initial 401 from the current workspace endpoint starts a guest. GET /api/v1/activity/ restores that workspace's latest document reviews and feedback. POST /api/v1/demo/reset/ drops the browser cookie. Prior data remains subject to normal guest expiration and cleanup. Reload after expiration or after resetting in another tab.

Sample review creation passes offline=true. The Playground uses the existing consent, input and spending checks. The local proxy shares the backend IP allowance across browsers. Do not use this loopback configuration for public hosting.

## Browser checks

With Google Chrome installed and both servers running, use `npm test` from frontend. Playwright exercises desktop and mobile sizes, a second isolated context, refresh, keyboard entry, both prompt results and a simulated 503. Test captures go to frontend/test-results. See the [visual comparison](screenshots/README.md). The 503 is intentional. Keep live inference disabled.

Each complete test run uses 20 sample/recalculation units and four Playground units. The hourly IP allowances are 60 and 10 respectively. For repeated screenshot checks, `VISUAL_ONLY=1 npm test` skips sending the prompt pair while keeping the consent and failure tests. Resetting a guest does not reset the IP allowance.
