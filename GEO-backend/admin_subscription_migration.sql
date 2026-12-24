-- Development migration. Apply only after confirming the database target.
BEGIN;
CREATE TABLE public.admin_audit_log (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    actor TEXT NOT NULL,
    affected_user UUID NOT NULL REFERENCES public.users(id),
    action TEXT NOT NULL,
    previous_values JSONB NOT NULL,
    new_values JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
ALTER TABLE public.admin_audit_log ENABLE ROW LEVEL SECURITY;
GRANT SELECT ON public.admin_audit_log TO service_role;

CREATE FUNCTION public.admin_set_subscription(
    p_user_id UUID, p_actor TEXT, p_plan TEXT, p_end TIMESTAMPTZ,
    p_expected_plan TEXT, p_expected_end TIMESTAMPTZ
) RETURNS VOID LANGUAGE plpgsql SECURITY INVOKER SET search_path = public AS $$
DECLARE old_user public.users%ROWTYPE;
BEGIN
    IF p_actor IS NULL OR btrim(p_actor) = '' THEN RAISE EXCEPTION 'Actor required'; END IF;
    IF p_plan IS NULL OR p_plan NOT IN ('free', 'lite', 'growth', 'custom', 'pro', 'enterprise') THEN
        RAISE EXCEPTION 'Invalid plan';
    END IF;
    IF (p_plan = 'free' AND p_end IS NOT NULL) OR (p_plan <> 'free' AND p_end IS NULL) THEN
        RAISE EXCEPTION 'Invalid expiry';
    END IF;
    SELECT * INTO old_user FROM public.users WHERE id = p_user_id FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'User not found'; END IF;
    IF old_user.subscription_plan IS DISTINCT FROM p_expected_plan OR old_user.subscription_end IS DISTINCT FROM p_expected_end THEN
        RAISE EXCEPTION 'Subscription changed; refresh and retry';
    END IF;
    UPDATE public.users SET subscription_plan = p_plan,
        subscription_status = CASE WHEN p_plan = 'free' OR p_end <= now() THEN 'inactive' ELSE 'active' END,
        subscription_end = p_end, updated_at = now() WHERE id = p_user_id;
    INSERT INTO public.admin_audit_log(actor, affected_user, action, previous_values, new_values)
    VALUES (p_actor, p_user_id, 'subscription_changed',
        jsonb_build_object('plan', old_user.subscription_plan, 'status', old_user.subscription_status, 'expiry', old_user.subscription_end),
        jsonb_build_object('plan', p_plan, 'status', CASE WHEN p_plan = 'free' OR p_end <= now() THEN 'inactive' ELSE 'active' END, 'expiry', p_end));
END;
$$;
REVOKE ALL ON FUNCTION public.admin_set_subscription(UUID,TEXT,TEXT,TIMESTAMPTZ,TEXT,TIMESTAMPTZ) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.admin_set_subscription(UUID,TEXT,TEXT,TIMESTAMPTZ,TEXT,TIMESTAMPTZ) TO service_role;
GRANT INSERT ON public.admin_audit_log TO service_role;
GRANT USAGE, SELECT ON SEQUENCE public.admin_audit_log_id_seq TO service_role;
COMMIT;
