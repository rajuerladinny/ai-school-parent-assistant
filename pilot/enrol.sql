-- Create only new, locked family accounts. Existing credentials cannot be replaced.
CREATE FUNCTION pilot.enrol(target bigint, login text, ticket text) RETURNS bigint
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE account_key bigint;
BEGIN
 IF login !~ '^[a-z0-9_.][a-z0-9_.-]{2,79}$' OR ticket !~ '^[0-9a-f]{64}$'
 OR NOT EXISTS (SELECT 1 FROM public.schools WHERE id=target AND active)
 THEN RAISE EXCEPTION 'Invalid enrolment'; END IF;
 INSERT INTO public.parent_accounts(school_id,username,display_name,salt,password_hash)
 VALUES(target,login,login,'00','locked') ON CONFLICT DO NOTHING RETURNING id INTO account_key;
 IF account_key IS NULL THEN RETURN NULL; END IF;
 INSERT INTO pilot.invites(digest,school,kind,account) VALUES(ticket,target,'parent',account_key);
 RETURN account_key;
END $$;
REVOKE ALL ON FUNCTION pilot.enrol(bigint,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION pilot.enrol(bigint,text,text) TO school_pilot_runtime;
