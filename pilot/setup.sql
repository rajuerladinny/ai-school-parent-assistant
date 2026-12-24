-- Display settings never change the login slug or grant class access.
CREATE TABLE pilot.profiles (
 school bigint PRIMARY KEY REFERENCES public.schools(id),
 title text NOT NULL CHECK(length(title) BETWEEN 2 AND 80),
 emblem text NOT NULL CHECK(emblem IN ('Book','Sun','Leaf')),
 sections text NOT NULL
);
CREATE TRIGGER profile_changes AFTER INSERT OR UPDATE ON pilot.profiles
 FOR EACH ROW EXECUTE FUNCTION pilot.record_change();
GRANT SELECT,INSERT,UPDATE ON pilot.profiles TO school_pilot_runtime;
