BEGIN;
-- Keep the immutable user identifier after an account is removed.
ALTER TABLE public.admin_audit_log DROP CONSTRAINT admin_audit_log_affected_user_fkey;

CREATE FUNCTION public.admin_delete_user(p_user_id UUID, p_email TEXT, p_actor TEXT)
RETURNS VOID LANGUAGE plpgsql SECURITY INVOKER SET search_path = public AS $$
DECLARE old_user public.users%ROWTYPE;
BEGIN
  IF p_actor IS NULL OR btrim(p_actor) = '' THEN RAISE EXCEPTION 'Actor required'; END IF;
  SELECT * INTO old_user FROM public.users WHERE id = p_user_id FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'User not found'; END IF;
  IF old_user.email IS DISTINCT FROM p_email THEN RAISE EXCEPTION 'Email confirmation does not match'; END IF;
  DELETE FROM public.users WHERE id = p_user_id;
  INSERT INTO public.admin_audit_log(actor, affected_user, action, previous_values, new_values)
    VALUES (p_actor, p_user_id, 'user_deleted',
      jsonb_build_object('email', old_user.email, 'plan', old_user.subscription_plan,
                         'status', old_user.subscription_status, 'expiry', old_user.subscription_end),
      '{}'::jsonb);
END;
$$;
REVOKE ALL ON FUNCTION public.admin_delete_user(UUID,TEXT,TEXT) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.admin_delete_user(UUID,TEXT,TEXT) TO service_role;
COMMIT;
