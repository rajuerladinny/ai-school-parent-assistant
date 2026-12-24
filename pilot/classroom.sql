CREATE TABLE pilot.attendance (
 school bigint NOT NULL, parent bigint NOT NULL, section text NOT NULL, child bigint NOT NULL,
 day date NOT NULL, status text NOT NULL CHECK(status IN ('Present','Absent','Late')),
 author bigint NOT NULL, PRIMARY KEY(child,day),
 FOREIGN KEY(school,parent,section,child) REFERENCES public.family_children(school,parent,section,id) ON DELETE CASCADE
);
CREATE TABLE pilot.homework (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 school bigint NOT NULL, parent bigint NOT NULL, section text NOT NULL, child bigint NOT NULL,
 due date NOT NULL, assignment text NOT NULL, author bigint NOT NULL,
 submission text, feedback text, UNIQUE(child,due,assignment),
 FOREIGN KEY(school,parent,section,child) REFERENCES public.family_children(school,parent,section,id) ON DELETE CASCADE
);
GRANT SELECT,INSERT,UPDATE ON pilot.attendance,pilot.homework TO school_pilot_runtime;
GRANT USAGE ON SEQUENCE pilot.homework_id_seq TO school_pilot_runtime;
CREATE TRIGGER attendance_changes AFTER INSERT OR UPDATE OR DELETE ON pilot.attendance
 FOR EACH ROW EXECUTE FUNCTION pilot.record_change();
CREATE TRIGGER homework_changes AFTER INSERT OR UPDATE OR DELETE ON pilot.homework
 FOR EACH ROW EXECUTE FUNCTION pilot.record_change();
