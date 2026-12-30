BEGIN;

ALTER TABLE public.users ADD COLUMN custom_project_limit integer
    CHECK (custom_project_limit > 0);

CREATE OR REPLACE FUNCTION public.admin_set_subscription(
    p_user_id UUID, p_actor TEXT, p_plan TEXT, p_end TIMESTAMPTZ,
    p_expected_plan TEXT, p_expected_end TIMESTAMPTZ,
    p_custom_limit INTEGER, p_expected_custom_limit INTEGER
) RETURNS VOID LANGUAGE plpgsql SECURITY INVOKER SET search_path = public AS $$
DECLARE old_user public.users%ROWTYPE;
BEGIN
    IF p_actor IS NULL OR btrim(p_actor) = '' THEN RAISE EXCEPTION 'Actor required'; END IF;
    IF p_plan IS NULL OR p_plan NOT IN ('free', 'lite plan', 'growth plan', 'custom plan', 'pro plan', 'enterprise') THEN
        RAISE EXCEPTION 'Invalid plan';
    END IF;
    IF (p_plan = 'free' AND p_end IS NOT NULL) OR (p_plan <> 'free' AND p_end IS NULL) THEN
        RAISE EXCEPTION 'Invalid expiry';
    END IF;
    IF (p_custom_limit IS NOT NULL AND (p_plan <> 'custom plan' OR p_custom_limit < 1)) THEN
        RAISE EXCEPTION 'Invalid Custom project limit';
    END IF;
    SELECT * INTO old_user FROM public.users WHERE id = p_user_id FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'User not found'; END IF;
    IF old_user.subscription_plan IS DISTINCT FROM p_expected_plan OR old_user.subscription_end IS DISTINCT FROM p_expected_end
       OR old_user.custom_project_limit IS DISTINCT FROM p_expected_custom_limit THEN
        RAISE EXCEPTION 'Subscription changed; refresh and retry';
    END IF;
    UPDATE public.users SET subscription_plan = p_plan,
        subscription_status = CASE WHEN p_plan = 'free' OR p_end <= now() THEN 'inactive' ELSE 'active' END,
        subscription_end = p_end, custom_project_limit = p_custom_limit, updated_at = now() WHERE id = p_user_id;
    INSERT INTO public.admin_audit_log(actor, affected_user, action, previous_values, new_values)
    VALUES (p_actor, p_user_id, CASE
          WHEN old_user.subscription_plan = p_plan
           AND old_user.subscription_end IS NOT DISTINCT FROM p_end
           AND old_user.custom_project_limit IS DISTINCT FROM p_custom_limit
          THEN 'custom_project_limit_changed' ELSE 'subscription_changed' END,
        jsonb_build_object('plan', old_user.subscription_plan, 'status', old_user.subscription_status, 'expiry', old_user.subscription_end,
                           'project_limit', CASE WHEN lower(old_user.subscription_plan) IN ('custom', 'custom plan') THEN coalesce(old_user.custom_project_limit, 20) END),
        jsonb_build_object('plan', p_plan, 'status', CASE WHEN p_plan = 'free' OR p_end <= now() THEN 'inactive' ELSE 'active' END, 'expiry', p_end,
                           'project_limit', CASE WHEN p_plan = 'custom plan' THEN coalesce(p_custom_limit, 20) END));
END;
$$;

REVOKE ALL ON FUNCTION public.admin_set_subscription(uuid,text,text,timestamptz,text,timestamptz,integer,integer)
    FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.admin_set_subscription(uuid,text,text,timestamptz,text,timestamptz,integer,integer)
    TO service_role;

CREATE FUNCTION public.enforce_custom_project_limit() RETURNS trigger
LANGUAGE plpgsql SET search_path = '' AS $$
DECLARE
    owner_subscription record;
    project_limit integer;
BEGIN
    -- Serialize project creation and subscription updates for this owner.
    SELECT subscription_plan, subscription_status, subscription_end, custom_project_limit
      INTO owner_subscription FROM public.users WHERE id = NEW.user_id FOR UPDATE;

    IF lower(owner_subscription.subscription_plan) IN ('custom', 'custom plan') THEN
        project_limit := CASE
            WHEN owner_subscription.subscription_status = 'active'
             AND owner_subscription.subscription_end > clock_timestamp()
            THEN coalesce(owner_subscription.custom_project_limit, 20)
            ELSE 1
        END;
        IF (SELECT count(*) FROM public.projects WHERE user_id = NEW.user_id) >= project_limit THEN
            RAISE EXCEPTION USING ERRCODE = 'PT403',
              MESSAGE = format('Project limit reached (Max: %s)', project_limit);
        END IF;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER enforce_custom_project_limit
    BEFORE INSERT ON public.projects
    FOR EACH ROW EXECUTE FUNCTION public.enforce_custom_project_limit();

COMMIT;
