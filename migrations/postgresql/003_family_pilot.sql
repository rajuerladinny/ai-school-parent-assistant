-- Restrict relationships by school, family and section, including direct SQL writes.
ALTER TABLE parent_accounts ADD CONSTRAINT parent_school_identity UNIQUE (school_id,id);
ALTER TABLE staff_accounts ADD CONSTRAINT staff_school_identity UNIQUE (school_id,id);

CREATE TABLE circular_groups (
 school BIGINT NOT NULL, parent BIGINT NOT NULL, section TEXT NOT NULL,
 PRIMARY KEY (school,parent,section),
 FOREIGN KEY (school,parent) REFERENCES parent_accounts(school_id,id)
);

CREATE TABLE circulars (
 id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 school BIGINT NOT NULL, author BIGINT NOT NULL, section TEXT NOT NULL,
 digest TEXT, body TEXT NOT NULL, replaces BIGINT, publisher BIGINT,
 published TIMESTAMPTZ, retired SMALLINT NOT NULL DEFAULT 0 CHECK (retired IN (0,1)),
 UNIQUE (school,section,digest), UNIQUE (school,section,id),
 FOREIGN KEY (school,author) REFERENCES staff_accounts(school_id,id),
 FOREIGN KEY (school,publisher) REFERENCES staff_accounts(school_id,id),
 FOREIGN KEY (school,section,replaces) REFERENCES circulars(school,section,id),
 CHECK ((published IS NULL) = (publisher IS NULL)),
 CHECK ((body::jsonb ->> 'section') IS NOT DISTINCT FROM section)
);

CREATE TABLE circular_receipts (
 school BIGINT NOT NULL, section TEXT NOT NULL, notice BIGINT NOT NULL, parent BIGINT NOT NULL,
 acknowledged SMALLINT NOT NULL DEFAULT 0 CHECK (acknowledged IN (0,1)),
 opened SMALLINT NOT NULL DEFAULT 0 CHECK (opened IN (0,1)),
 done TEXT NOT NULL DEFAULT '[]', packed TEXT NOT NULL DEFAULT '[]',
 PRIMARY KEY (notice,parent),
 FOREIGN KEY (school,section,notice) REFERENCES circulars(school,section,id),
 FOREIGN KEY (school,parent,section) REFERENCES circular_groups(school,parent,section) ON DELETE CASCADE
);
CREATE INDEX family_receipts_parent ON circular_receipts(parent,notice);

CREATE TABLE family_reports (
 id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 school BIGINT NOT NULL, parent BIGINT NOT NULL, section TEXT NOT NULL,
 student TEXT NOT NULL, term TEXT NOT NULL, assessed DATE NOT NULL,
 marks TEXT NOT NULL, author BIGINT NOT NULL, meeting TEXT,
 UNIQUE(school,parent,section,student,term),
 FOREIGN KEY (school,author) REFERENCES staff_accounts(school_id,id),
 FOREIGN KEY (school,parent,section) REFERENCES circular_groups(school,parent,section) ON DELETE CASCADE
);
