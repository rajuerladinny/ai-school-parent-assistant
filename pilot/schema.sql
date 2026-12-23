-- Applied once by the operator after version 005, on an isolated fictional database.
CREATE SCHEMA pilot;
REVOKE ALL ON SCHEMA pilot FROM PUBLIC;
CREATE TABLE pilot.release (version integer PRIMARY KEY CHECK(version=1));
INSERT INTO pilot.release VALUES (1);
CREATE TABLE pilot.assignments (
 school bigint REFERENCES schools, teacher bigint REFERENCES staff_accounts,
 section text NOT NULL, PRIMARY KEY(school,teacher,section)
);
CREATE TABLE pilot.invites (
 digest text PRIMARY KEY, school bigint REFERENCES schools, kind text CHECK(kind IN ('parent','staff')),
 account bigint NOT NULL, expires timestamptz NOT NULL DEFAULT now()+interval '24 hours',
 UNIQUE(school,kind,account)
);
CREATE TABLE pilot.attempts (
 bucket text PRIMARY KEY, start_at timestamptz NOT NULL, attempts integer NOT NULL
);
CREATE FUNCTION pilot.redeem(code_hash text, new_salt text, new_hash text)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE ticket pilot.invites;
BEGIN
 DELETE FROM pilot.invites WHERE digest=code_hash AND expires>now()
 AND school IN (SELECT id FROM public.schools WHERE active) RETURNING * INTO ticket;
 IF NOT FOUND THEN RETURN false; END IF;
 IF ticket.kind='parent' THEN
  UPDATE public.parent_accounts SET salt=new_salt,password_hash=new_hash
   WHERE id=ticket.account AND school_id=ticket.school AND enabled;
  IF NOT FOUND THEN RETURN false; END IF;
  DELETE FROM public.parent_sessions WHERE parent_id=ticket.account;
 ELSE
  UPDATE public.staff_accounts SET salt=new_salt,password_hash=new_hash
   WHERE id=ticket.account AND school_id=ticket.school AND enabled;
  IF NOT FOUND THEN RETURN false; END IF;
  DELETE FROM public.staff_sessions WHERE staff_id=ticket.account;
 END IF;
 RETURN true;
END $$;
REVOKE ALL ON FUNCTION pilot.redeem(text,text,text) FROM PUBLIC;
