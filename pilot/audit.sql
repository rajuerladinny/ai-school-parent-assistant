-- Owner-readable change metadata only. No marks, passwords, IPs, names or text.
CREATE TABLE pilot.changes (
 occurred timestamptz NOT NULL DEFAULT clock_timestamp(),
 entity text NOT NULL, operation text NOT NULL, school bigint NOT NULL
);
CREATE FUNCTION pilot.record_change() RETURNS trigger LANGUAGE plpgsql
 SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 INSERT INTO pilot.changes(entity,operation,school)
 VALUES(TG_TABLE_NAME,TG_OP,CASE WHEN TG_OP='DELETE' THEN OLD.school ELSE NEW.school END);
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION pilot.record_change() FROM PUBLIC;
DO $audit$
DECLARE relation text;
BEGIN
 FOREACH relation IN ARRAY ARRAY['family_children','family_reports','circulars','circular_groups',
 'circular_receipts','child_progress','reminder_preferences']
 LOOP
  EXECUTE format('CREATE TRIGGER pilot_changes AFTER INSERT OR UPDATE OR DELETE ON public.%I
   FOR EACH ROW EXECUTE FUNCTION pilot.record_change()',relation);
 END LOOP;
END $audit$;
