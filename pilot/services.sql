CREATE TABLE pilot.services (
 school bigint NOT NULL,parent bigint NOT NULL,section text NOT NULL,child bigint PRIMARY KEY,
 route text,stop text,stage text,updated timestamptz,
 amount integer,due date,reference text,
 FOREIGN KEY(school,parent,section,child) REFERENCES public.family_children(school,parent,section,id) ON DELETE CASCADE
);
GRANT SELECT,INSERT,UPDATE ON pilot.services TO school_pilot_runtime;
CREATE TRIGGER service_changes AFTER INSERT OR UPDATE OR DELETE ON pilot.services
 FOR EACH ROW EXECUTE FUNCTION pilot.record_change();
