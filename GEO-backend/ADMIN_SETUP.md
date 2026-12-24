# Super Admin test setup

The admin portal is separate from customer login. Set `ADMIN_USERNAME`, `ADMIN_PASSWORD_HASH` (a bcrypt hash), and a unique `ADMIN_JWT_SECRET` of at least 32 characters in the backend environment. Do not commit or expose these values to the frontend. Generate the hash interactively without putting the password in shell history:

```sh
python -c 'import getpass,bcrypt; print(bcrypt.hashpw(getpass.getpass().encode(),bcrypt.gensalt()).decode())'
```

Generate a separate signing secret with `python -c 'import secrets; print(secrets.token_urlsafe(48))'`. Restart the backend after configuring the variables. Visit `/admin/login`. The portal uses a two-hour admin token held in session storage; it is distinct from customer tokens.

Apply `admin_subscription_migration.sql` only to the verified test project; it is already applied there. The database function locks the user row, checks the previous plan and expiry, and writes both the subscription and audit row in one transaction. Manual changes do not call Razorpay. Existing projects and scheduler state are not changed. Scheduled projects can continue using paid provider APIs, incurring costs, even after expiry or downgrade.

This is a development implementation: before production, add durable rate limiting and lockout for admin login, assess token storage and session revocation, and review deployment security, database privileges, and observability. The customer frontend currently shows a two-prompt free limit while the backend enforces five; this change does not resolve that mismatch.
