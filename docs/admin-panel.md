# Enable the GEO admin panel

## Local test mode

Set `ADMIN_TEST_MODE=true` in `GEO-backend/.env`, restart the backend with `python app.py`, and start the frontend with `npm run dev`. Open http://localhost:3000 and sign in as `vipin@cogculture.agency` using the existing GEO account. Open http://localhost:3000/admin and look for the **Local test mode** banner.

The standard backend launcher binds to 127.0.0.1 in this mode. Use localhost directly without a proxy. Regular sign-in still uses Supabase. The admin endpoints only access 32 sample accounts in memory. Changes reset on backend restart. No migration, admin role assignment or secret key is needed for this test.

## Live setup

Remove `ADMIN_TEST_MODE` or set it to `false` before enabling live administration. Never enable demo mode on a deployed server.

The panel uses the existing GEO login and the Supabase project configured by `SUPABASE_URL`. Use a test project first. The account table must already have the columns from `GEO-backend/supabase_subscription_migration.sql`.

1. Register your own account through GEO and verify its UUID in **public.users** in Supabase. Only promote a trusted account you control.
2. Stop the backend. Keep the current publishable `SUPABASE_KEY`. Add `SUPABASE_SECRET_KEY` from the same project's secret API keys to **GEO-backend/.env**. Keep both the secret and a random, persistent `JWT_SECRET` on the backend only. Use the same JWT secret across backend instances. A change signs everyone out.
3. Run [supabase_admin_migration.sql](../GEO-backend/supabase_admin_migration.sql) in the Supabase SQL Editor. This revokes direct anonymous and authenticated access to public.users. Update any other clients reading that table before rollout. Existing users start active. The admin API stays disabled without the backend secret.
4. Replace the UUID placeholder below and run the statement in the SQL Editor. Confirm exactly one row for the intended email.

```sql
update public.users
set role = 'admin'
where id = 'YOUR-ACCOUNT-UUID'::uuid and is_active
returning id, email, role;
```

5. Restart the backend and frontend. Sign in again at http://localhost:3000/login. Admins land on http://localhost:3000/admin and can also open **Admin Panel** from their profile menu.

## Verification

Use a separate test user in a private window. Confirm that opening /admin shows an access message without redirecting to Pricing. Deactivate the test user, refresh the private window, and verify that sign-in is blocked. Reactivate the test user and sign in again. Check public.account_status_log for both events.

Active means access is enabled, including admins. Paid means an active subscription with a future end date. Today's count starts at midnight UTC. Last login is recorded on password and Google login after setup. A dash means there is no recorded login. Deactivation blocks protected requests while disabled. It does not cancel subscriptions or scheduled jobs, or permanently revoke unexpired tokens following reactivation.

Run `python -m unittest test_admin` from GEO-backend with its virtual environment active for the mocked API tests.
