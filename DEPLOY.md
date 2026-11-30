# Deploy HelpMate on Render and Vercel

## Publish the source

Extract this release. Put the contents of the folder containing render.yaml into your Git checkout so render.yaml sits at the repository root. Review, commit and push the changes to the branch you intend to deploy. Keep credentials in the provider dashboards. If this is an upgrade, take a database backup and test the migration on a copy first. Provisioning a new Render database starts an empty installation.

## Deploy the backend

Open https://dashboard.render.com and choose New → Blueprint. Connect the repository and select the release branch. Review the monthly estimate before applying. The Blueprint selects Singapore, one paid web instance and a paid PostgreSQL database with 1 GB of disk. Adjust the region and sizing in render.yaml before provisioning if needed. The database accepts private connections only.

Set FRONTEND_ORIGIN to the exact stable HTTPS address you control for the frontend, without a trailing slash. If the Vercel domain has not been assigned yet, use https://frontend.invalid temporarily and replace it immediately after Vercel assigns the domain. The API runs the database migration before starting. Open the Render service URL followed by /api/ready and check for {"status":"ready"}. Copy the actual service URL from the dashboard.

The container runs a dedicated temporary Redis process accessible through a local Unix socket. Keep one API instance with this configuration. Redeploying or restarting it discards pending evidence and affected workers must resubmit. Accounts, worker photos, review outcomes, chats and transaction records persist in PostgreSQL. Avoid enabling request-body capture or attaching a disk to the review store. Set VERIFICATION_MEETING_INSTRUCTIONS to the real meeting arrangements before inviting workers.

## Deploy the frontend

Open https://vercel.com/new and import the same repository and branch. Set Root Directory to frontend, select Vite, and set the Production environment variable VITE_API_URL to the actual Render HTTPS service URL, without /api or a trailing slash. Select a Vercel plan suitable for your commercial site. Deploy, copy the stable production domain, then update FRONTEND_ORIGIN on Render and apply the configuration. Changes to VITE_API_URL require a fresh frontend build. Use a separate backend for previews.

## Enable staff and checkout

Open the Render API service Shell and run these commands separately. Each prompts for a new staff identity and password.

    python -m app.admin --role admin
    python -m app.admin --role reviewer

In Stripe test mode create a webhook destination at your actual Render service URL followed by /api/orders/webhook. Subscribe to checkout.session.completed and checkout.session.expired. In Render set STRIPE_SECRET_KEY and STRIPE_WEBHOOK_SECRET to the matching test credentials. Keep both exclusively on Render. The readiness endpoint checks the database schema and review store connection. Payment verification requires a separate test transaction.

## Run one full hire before inviting users

1. Register separate hirer and worker accounts. Confirm an under-15 signup fails. Verify that a worker cannot enter the admin panel.
2. Post a job, apply as the worker, negotiate the full fare, and accept as the hirer. Try rejecting a second application. Refresh the /applications page directly.
3. Complete a Stripe test checkout. Check Stripe reports successful webhook delivery and HelpMate marks the correct hire paid once. Exercise cancellation and an expired session. Confirm the browser return alone cannot release a contact.
4. On a ₹1,000 hire, the admin should see ₹100 for one day and ₹150 for a longer duration. Check each party sees the agreed amount. Confirm a staff member can arrange the introduction. Worker payouts and refunds require a manual operating process.
5. Use synthetic evidence to check reviewer access, withdrawal and deletion after a decision. Check a driver cannot list driving services before a reviewer approves a current licence.
6. Verify database backup and restore, configure service and payment failure alerts, and record who handles support, refunds, and pending reviews. After these checks, configure the live Stripe credentials and the live webhook signing secret together. Monitor the first authorized live transaction through settlement.

If checkout fails, compare Stripe mode, URL, event delivery and signing secret. If login works locally but fails on the site, compare the browser's API request origin to VITE_API_URL and the browser address to FRONTEND_ORIGIN. If a release fails, inspect the first failing migration or health check in Render. Roll back application code to the last compatible version. Restoring database data requires a separate decision.
