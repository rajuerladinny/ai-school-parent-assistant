CREATE TABLE pilot.plans (
 school bigint NOT NULL,parent bigint NOT NULL,section text NOT NULL,child bigint NOT NULL,
 week date NOT NULL,minutes integer NOT NULL CHECK(minutes BETWEEN 5 AND 60),
 focus text NOT NULL CHECK(length(focus) BETWEEN 1 AND 120),
 PRIMARY KEY(child,week),
 FOREIGN KEY(school,parent,section,child) REFERENCES public.family_children(school,parent,section,id) ON DELETE CASCADE
);
GRANT SELECT,INSERT,UPDATE ON pilot.plans TO school_pilot_runtime;
CREATE TRIGGER plan_changes AFTER INSERT OR UPDATE OR DELETE ON pilot.plans
 FOR EACH ROW EXECUTE FUNCTION pilot.record_change();
