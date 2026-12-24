CREATE TABLE pilot.contact (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 school bigint NOT NULL, parent bigint NOT NULL, section text NOT NULL, child bigint NOT NULL,
 teacher bigint REFERENCES public.staff_accounts(id),
 from_family boolean NOT NULL, body text NOT NULL,
 sent timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY(school,parent,section,child) REFERENCES public.family_children(school,parent,section,id) ON DELETE CASCADE
);
CREATE TABLE pilot.meetings (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 school bigint NOT NULL, parent bigint NOT NULL, section text NOT NULL, child bigint NOT NULL,
 teacher bigint NOT NULL REFERENCES public.staff_accounts(id),
 starts timestamptz NOT NULL, booked boolean NOT NULL DEFAULT false,
 UNIQUE(teacher,starts),
 FOREIGN KEY(school,parent,section,child) REFERENCES public.family_children(school,parent,section,id) ON DELETE CASCADE
);
CREATE UNIQUE INDEX family_slot ON pilot.meetings(parent,starts) WHERE booked;
GRANT SELECT,INSERT ON pilot.contact,pilot.meetings TO school_pilot_runtime;
GRANT UPDATE(booked) ON pilot.meetings TO school_pilot_runtime;
GRANT USAGE ON SEQUENCE pilot.contact_id_seq,pilot.meetings_id_seq TO school_pilot_runtime;
CREATE TRIGGER contact_changes AFTER INSERT OR DELETE ON pilot.contact
 FOR EACH ROW EXECUTE FUNCTION pilot.record_change();
CREATE TRIGGER meeting_changes AFTER INSERT OR UPDATE OR DELETE ON pilot.meetings
 FOR EACH ROW EXECUTE FUNCTION pilot.record_change();
