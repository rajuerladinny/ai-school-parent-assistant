GRANT USAGE ON SCHEMA pilot TO school_pilot_runtime;
GRANT SELECT ON pilot.release,pilot.assignments,public.knowledge TO school_pilot_runtime;
GRANT SELECT,INSERT,UPDATE,DELETE ON pilot.attempts TO school_pilot_runtime;
GRANT EXECUTE ON FUNCTION pilot.redeem(text,text,text) TO school_pilot_runtime;
