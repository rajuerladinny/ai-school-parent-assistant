CREATE TABLE reminder_preferences (
 school BIGINT NOT NULL, parent BIGINT NOT NULL,
 settings TEXT NOT NULL,
 PRIMARY KEY (school,parent),
 FOREIGN KEY (school,parent) REFERENCES parent_accounts(school_id,id) ON DELETE CASCADE
);

CREATE TABLE reminder_attempts (
 school BIGINT NOT NULL, parent BIGINT NOT NULL, school_day TEXT NOT NULL,
 channel TEXT NOT NULL CHECK (channel IN ('email','whatsapp')),
 outcome TEXT NOT NULL CHECK (outcome IN ('claimed','accepted','uncertain')),
 PRIMARY KEY (school,parent,school_day,channel),
 FOREIGN KEY (school,parent) REFERENCES reminder_preferences(school,parent) ON DELETE CASCADE
);
