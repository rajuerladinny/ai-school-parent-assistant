CREATE TABLE family_children (
 id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 school BIGINT NOT NULL, parent BIGINT NOT NULL, section TEXT NOT NULL,
 student TEXT NOT NULL, student_code TEXT NOT NULL,
 alerts SMALLINT NOT NULL DEFAULT 1 CHECK (alerts IN (0,1)),
 UNIQUE(school,parent,student_code), UNIQUE(school,parent,section,student),
 UNIQUE(school,parent,section,id),
 FOREIGN KEY(school,parent,section) REFERENCES circular_groups(school,parent,section) ON DELETE CASCADE
);

CREATE TABLE child_progress (
 school BIGINT NOT NULL, parent BIGINT NOT NULL, section TEXT NOT NULL,
 child BIGINT NOT NULL, notice BIGINT NOT NULL,
 done TEXT NOT NULL DEFAULT '[]', packed TEXT NOT NULL DEFAULT '[]',
 PRIMARY KEY(child,notice),
 FOREIGN KEY(school,parent,section,child) REFERENCES family_children(school,parent,section,id) ON DELETE CASCADE,
 FOREIGN KEY(school,section,notice) REFERENCES circulars(school,section,id) ON DELETE CASCADE,
 FOREIGN KEY(notice,parent) REFERENCES circular_receipts(notice,parent) ON DELETE CASCADE
);
