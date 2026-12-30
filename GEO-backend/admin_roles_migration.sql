-- Draft for review; do not apply until the target database and existing schema are verified.
BEGIN;

CREATE TABLE public.admin_roles (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 100),
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (lower(btrim(name)) <> 'super admin')
);
CREATE UNIQUE INDEX admin_roles_name_unique ON public.admin_roles (lower(btrim(name)));

-- Lock a shared key before counting so concurrent inserts cannot exceed five roles.
CREATE FUNCTION public.admin_enforce_role_limit() RETURNS trigger
LANGUAGE plpgsql SET search_path = public AS $$
BEGIN
    PERFORM pg_advisory_xact_lock(420317, 1);
    IF (SELECT count(*) FROM public.admin_roles) >= 5 THEN
        RAISE EXCEPTION 'Maximum of five additional admin roles';
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER admin_roles_limit BEFORE INSERT ON public.admin_roles
FOR EACH ROW EXECUTE FUNCTION public.admin_enforce_role_limit();

CREATE TABLE public.admin_accounts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    username text NOT NULL CHECK (length(btrim(username)) BETWEEN 1 AND 150),
    password_hash text NOT NULL,
    role_id uuid NOT NULL REFERENCES public.admin_roles(id) ON DELETE RESTRICT,
    enabled boolean NOT NULL DEFAULT true,
    must_change_password boolean NOT NULL DEFAULT true,
    session_version integer NOT NULL DEFAULT 1,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX admin_accounts_username_unique ON public.admin_accounts (lower(btrim(username)));
CREATE INDEX admin_accounts_role_id_idx ON public.admin_accounts (role_id);

CREATE TABLE public.admin_role_permissions (
    role_id uuid NOT NULL REFERENCES public.admin_roles(id) ON DELETE CASCADE,
    permission text NOT NULL CHECK (permission IN (
        'users.read', 'users.manage', 'subscriptions.read', 'subscriptions.manage',
        'projects.read', 'payments.read', 'system_health.read', 'failure_logs.read'
    )),
    PRIMARY KEY (role_id, permission)
);

ALTER TABLE public.admin_roles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.admin_accounts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.admin_role_permissions ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.admin_roles, public.admin_accounts, public.admin_role_permissions FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.admin_roles, public.admin_accounts, public.admin_role_permissions TO service_role;
COMMIT;
