# HelpMate²

HelpMate connects hiring customers with local cooks, maids, drivers and other workers. Its AgriBrain section supports farm records, field devices and a marketplace priced in INR.

Deploy the API to Render and the frontend to Vercel with the [deployment guide](DEPLOY.md).

## First run

Use Python 3.12 and Node 22. From the backend directory on Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
```

Set SECRET_KEY in .env to the generated value. On Linux use .venv/bin/python in the following commands.

```powershell
.\.venv\Scripts\python.exe -m app.migrate
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

In another terminal open the frontend directory, run `npm ci` and `npm run dev`. Open http://localhost:5173. SQLite stores local data in the backend directory. For an administrator, run `python -m app.admin` using the backend environment on the trusted server. This creates a separate account and prompts for its password.

## Accounts and hiring

Registration accepts customer (hirer), worker and farmer roles. Cooks and maids use the worker role and enter their skills on their profile. The server checks the submitted birth date against a minimum age of 15. Birth dates are self-declared. Age documentation, guardian consent and job-specific employment eligibility require separate operational decisions before offering work to minors.

Workers can apply and follow their applications. Hirers review their own applicants in the Hiring inbox and can negotiate the full fare in a private conversation. Registering or editing a worker profile cannot grant admin access. Passwords use Argon2id. Existing bcrypt passwords continue to work. Sessions expire after one hour by default and logout revokes the session. Set ACCESS_TOKEN_EXPIRE_MINUTES to adjust. Authentication throttles use the database and the trusted client IP.

## Payments and orders

A farmer publishes a listing from Marketplace. A signed-in buyer can order whole quantities from 1 through 1000 and choose cash at pickup, or card if configured. The API calculates INR totals in paise, rejects unknown checkout fields and caps the total at ₹999,999.99. My orders shows purchases and farmer sales. Admin overview allows a trusted operator to confirm cash actually received. Hosted checkout also supports full-duration hiring payments. Helper payouts are handled separately.

For Stripe, set STRIPE_SECRET_KEY and STRIPE_WEBHOOK_SECRET on the backend. Configure the endpoint `POST /api/orders/webhook` for `checkout.session.completed` and `checkout.session.expired`. Use an account enabled for INR card payments. Set FRONTEND_ORIGIN to the exact frontend origin. The hosted page collects card details. The server checks the signature, checkout session, order reference, currency, total and payment status. Buyers can resume a pending payment from My orders. Retry the original order request with the same request_id. Investigate a pending order with no recorded provider ID older than 23 hours against the provider dashboard before creating another charge. Confirm a real test-mode payment, cancellation and webhook delivery on staging before enabling live keys. Seller settlement, refunds and disputes need a merchant operating process.

## Updating an existing installation

Back up the database and test restoring it. Stop the previous service. Run `python -m app.migrate` once before starting API workers. It preserves existing records, adds nullable birth dates and creates session, order and throttling tables. A case-insensitive email collision or duplicate application stops migration for review. Old bearer tokens expire at upgrade. Existing users confirm their date of birth at their next successful password login. Review previous pending device commands before enabling hardware. Rotate any database password, signing secret or device credential used from an earlier example file.

## Deployment and verification

- Use PostgreSQL via DATABASE_URL (postgresql+psycopg), HTTPS and a secret manager. Run the migration as a release step. Start the API with `uvicorn app.main:app --host 0.0.0.0 --port 8000`. Configure trusted proxy addresses explicitly if forwarding client IPs. Limit request bodies at the ingress (for example 9 MiB for crop uploads and a smaller limit on other routes). Monitor errors and payment webhook retries. Do not log authorization headers, birth dates or passwords.
- Build the frontend with `npm ci` and `npm run build`. Set VITE_API_URL to the public API origin at build time for a separate backend. Serve dist over HTTPS with a fallback to index.html for frontend routes. The included build uses same-origin /api. Forward /api to the backend when using that build.
- Backend regression suite from backend: `python -m unittest discover -s tests`. It uses a temporary SQLite database and a simulated card provider. Frontend build from frontend: `npm run build`.
- Configure per-device credentials in DEVICE_BINDINGS. Example shape: `{"esp32-01":{"farm_id":1,"key":"<unique random secret of 32 or more characters>"}}`. Set the same unique key in that device's firmware. Only the assigned farm owner may send commands. Firmware is a hardware template with sensor stubs. Validate interlocks and hardware before field use. The crop image endpoint is a demo and returns no diagnosis.

## Worker verification and portraits

Run the migration again to create worker_photos and worker_reviews. Worker photos are optional, re-encoded without original metadata and displayed to signed-in hirers. Removing a portrait removes it from the live database. Define a separate retention period for ordinary account backups.

Provision a dedicated HelpMate reviewer from the backend environment with `python -m app.admin --role reviewer`. A reviewer signs in at the usual login page and opens the Review desk. Marketplace admins have no evidence access. Establish a staffed, in-person review location or appointment channel, and set VERIFICATION_MEETING_INSTRUCTIONS to its real address, hours or booking contact. Workers see this on their profile before submitting.

Temporary evidence needs a **dedicated memory-only Redis** instance. For local development with Docker:

```sh
docker run --rm --name helpmate-private-review -p 127.0.0.1:6380:6379 redis:7-alpine redis-server --save "" --appendonly no --slowlog-log-slower-than -1 --maxmemory 128mb --maxmemory-policy noeviction
```

Set VERIFICATION_REDIS_URL=redis://127.0.0.1:6380/0 in backend/.env and restart the API. In production isolate the instance on a private network, use authenticated TLS, restrict access to the backend, and disable persistence, backups, replicas, command tracing, swapping and core dumps. Permit the application to GET, SET, EXISTS, DEL and CONFIG GET for its review store. Public Redis endpoints and shared caches are unsuitable. The API checks persistence and slow-log settings before accepting sensitive material. Configure the reverse proxy and APM to skip request/response body logging, disk buffering and caching for verification routes. Repeatedly test expiry, withdrawal and deletion in the deployed environment.

Workers aged 18 or older can optionally submit temporary work history, experience notes and a redacted work reference. Arrange the ID check in person. Staff compare the worker's reference to the pending case, carry out the applicable identity and experience checks and record their decision. The site does not perform UIDAI authentication or check criminal records. Workers may choose other photo ID. Before enabling the Aadhaar path, confirm applicable UIDAI requirements, staff training and an approved in-person verification procedure. After completing that setup, enable the optional choice with AADHAAR_IN_PERSON_ENABLED=true. Other photo ID remains available. Do not photograph cards, retain numbers, export documents or take screenshots. The site cannot control copies made outside it. Publish the operator's actual contact and privacy/grievance process and obtain local legal review for the collection and employment use before launch.

Pending evidence is held under one expiring key per request. It is removed at a decision or withdrawal and expires after 24 hours even when the application server is stopped. A store restart may end a pending review early. SQL retains only worker ID, review reference, status and expiry for the review feature. Account/profile, hiring and payment data are separate. The approved badge means staff reviewed the submitted materials at the time of the decision. It is not continuing verification of future profile changes.

## Admin panel

From the backend virtual environment run `python -m app.admin --role admin` to create a staff account. Sign in through the regular login page, then open **Admin** or visit `/admin`.

- **Job offerings** searches by title, hirer or location. Confirming deletion removes the offering and its applications.
- **People** searches by name, email or role. Confirming deletion revokes sessions, removes profiles, portraits, job postings, applications and pending verification evidence, and anonymizes the account. Historical order records retain internal references for payment reconciliation. Seller listings disappear from sale and retired farm IDs cannot be reassigned to a new farmer. The panel prevents deleting the currently signed-in admin. If pending evidence cannot be removed, retry after the private review store is available.
- **Orders** shows recent orders and allows staff to confirm cash received. The separate reviewer role only grants access to the verification desk.

## Job board, service listings and driver licences

After upgrading, run `python -m app.migrate` from the backend environment before serving requests, then rebuild and deploy the frontend. Existing job durations appear as unspecified. Existing published profiles remain listed except where a driving licence check is required.

Hirers select **Post a job** and choose 1 day, 7 days, 1 month or 1 year. Workers open **My profile**, choose a service, select their available durations and turn on **List me in the worker directory**. Turning it off hides their entry from hirers. Use the Jobs / Workers tabs and service, location and duration controls to search.

Drivers use **Request licence check** on their profile and show the original licence to the designated HelpMate reviewer in person. Configure VERIFICATION_MEETING_INSTRUCTIONS with actual appointment details. Reviewers open the **Driving licence checks** section in the Review desk, check the licence and enter its expiry. The system retains the result and expiry, without collecting a licence number or scan. Driving listings, applications and acceptance require current approval. Expired checks can be renewed. The recorded check is an in-person staff decision; no government database lookup is performed. Hirers should select Driving for driving duties.

The banner uses a locally bundled landscape photograph from Unsplash (image asset photo-1500382017468-9049fed747ef), at 80% opacity with a separate contrast gradient.

## Service homepage

The homepage groups services into cooks, drivers, cleaners, housekeepers, caregivers and farm workers. Choosing a tile changes the service details. Location and hire duration carry over into the worker directory or job board. Visitors sign in as hirers to see worker profiles. The cover photographs illustrate services. Individual worker profiles use their own uploaded portraits.

Service photography is bundled locally as WebP. Pexels source photographs: [cooking](https://www.pexels.com/photo/8629080/), [driving](https://www.pexels.com/photo/4391485/), [cleaning](https://www.pexels.com/photo/9462746/), [housekeeping](https://www.pexels.com/photo/6466227/), [caregiving](https://www.pexels.com/photo/29372727/), [farm work](https://www.pexels.com/photo/4975359/).

## Hiring inbox, full fares and introductions

Run the database migration before serving this release. Helpers apply with a total INR quote for the entire selected duration and can revise it from Applications until the hirer accepts. For older jobs with no duration the helper chooses a term. The hirer sees the agreed total and the helper sees the quote and their expected payout. Only the admin ledger returns the platform commission and rate. The hirer can reject or accept the displayed quote revision. Acceptance freezes the agreed figures. Existing accepted applications from before this release are historical and do not create retroactive charges.

One-day hires allocate 10% to HelpMate. Seven-day, one-month and one-year hires allocate 15%. The server settings HIRE_ONE_DAY_PERCENT and HIRE_LONGER_PERCENT control new or revised quotes. Accepted fares keep their recorded rate. The fee is deducted from the agreed total, rounded to the nearest paise. The admin figure represents gross platform commission from confirmed payments, before payment-processing costs, taxes and any later refunds.

Configure Stripe and the signed checkout webhook described above. The same endpoint handles both marketplace and hiring sessions. Test a completed, cancelled and expired hire checkout on staging. The payment return route is /applications. If a payment attempt has no session ID after 23 hours, reconcile it in Stripe before issuing another charge. Never manually mark a pending hire paid from a browser return.

In Admin → Hiring payments, staff can review full fares, quote revisions, balances and confirmed commission, then share contact details for paid hires. Participants can view released details in their conversation. Staff may also contact them manually using the paid ledger. The amount labelled helper’s share is a payable balance calculation. Automated bank transfers, refunds, disputes and automatic phone/email outreach are outside this implementation. Arrange settlement and reconciliation with the merchant account before live use.
