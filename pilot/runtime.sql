GRANT USAGE ON SCHEMA public TO school_pilot_runtime;
GRANT SELECT ON schools,staff_accounts,parent_accounts,escalations TO school_pilot_runtime;
GRANT SELECT,INSERT,DELETE ON parent_sessions,staff_sessions,circular_groups TO school_pilot_runtime;
GRANT SELECT,INSERT,UPDATE ON circulars,family_reports,family_children,child_progress,
 reminder_preferences,reminder_attempts TO school_pilot_runtime;
GRANT SELECT,INSERT,UPDATE,DELETE ON circular_receipts TO school_pilot_runtime;
GRANT USAGE ON SEQUENCE circulars_id_seq,family_reports_id_seq,family_children_id_seq TO school_pilot_runtime;
