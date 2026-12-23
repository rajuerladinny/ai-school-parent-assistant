-- Run once on a new, empty fictional pilot after installing the restricted role.
-- These disabled-by-password accounts have no usable credential until activation.
DO $fixture$
DECLARE
 school_key bigint;
 teacher_key bigint;
 director_key bigint;
 notice_key bigint;
 parent_key bigint;
 i integer;
BEGIN
 IF EXISTS (SELECT 1 FROM schools) THEN RAISE EXCEPTION 'Requires a fresh pilot'; END IF;
 INSERT INTO schools(slug,name) VALUES ('sunrise','Sunrise Academy') RETURNING id INTO school_key;
 INSERT INTO staff_accounts(school_id,username,display_name,salt,password_hash,role)
 VALUES (school_key,'director','School office','00','locked','school_admin') RETURNING id INTO director_key;
 INSERT INTO staff_accounts(school_id,username,display_name,salt,password_hash,role)
 VALUES (school_key,'teacher','Class teacher','00','locked','staff') RETURNING id INTO teacher_key;
 INSERT INTO pilot.assignments VALUES(school_key,teacher_key,'5A');
 INSERT INTO staff_accounts(school_id,username,display_name,salt,password_hash,role)
 VALUES (school_key,'teacher2','Second teacher','00','locked','staff');
 INSERT INTO pilot.assignments SELECT school_key,id,'5A' FROM staff_accounts WHERE username='teacher2';
 INSERT INTO knowledge(school_id,topic,answer,source) VALUES
 (school_key,'School timings hours','Classes run from 8:30 AM to 3:30 PM, Monday to Friday.','Fictional school handbook'),
 (school_key,'Nut-free lunch','Please pack a nut-free lunch.','Fictional lunch policy');
 INSERT INTO circulars(school,author,section,digest,body,publisher,published)
 VALUES(school_key,teacher_key,'5A','fictional-garden-v1',
 jsonb_build_object('section','5A','title','Garden club','source','Bring a seed packet and a notebook for garden club.',
 'tasks',jsonb_build_array('Bring a seed packet'),'deadline',(now() AT TIME ZONE 'Asia/Kolkata')::date+1,
 'event_date',(now() AT TIME ZONE 'Asia/Kolkata')::date+1,'bring_on',(now() AT TIME ZONE 'Asia/Kolkata')::date+1,
 'bag',jsonb_build_array('Seed packet','Notebook'),'lesson','Draw and label the parts of a plant.',
 'lesson_date',(now() AT TIME ZONE 'Asia/Kolkata')::date-1,
 'translation',E'Telugu\nతోటపని కోసం విత్తనాల ప్యాకెట్, నోట్‌బుక్ తీసుకురండి.')::text,
 director_key,now()) RETURNING id INTO notice_key;
 FOR i IN 1..20 LOOP
  INSERT INTO parent_accounts(school_id,username,display_name,salt,password_hash)
  VALUES(school_key,CASE WHEN i=1 THEN 'family' ELSE 'family'||i END,'Family '||i,'00','locked') RETURNING id INTO parent_key;
  INSERT INTO circular_groups VALUES(school_key,parent_key,'5A');
  INSERT INTO family_children(school,parent,section,student,student_code)
  VALUES(school_key,parent_key,'5A',CASE WHEN i=1 THEN 'Aanya' ELSE 'Learner '||i END,'S'||i);
  INSERT INTO circular_receipts(school,section,notice,parent) VALUES(school_key,'5A',notice_key,parent_key);
  IF i=1 THEN
   INSERT INTO family_reports(school,parent,section,student,term,assessed,marks,author)
   VALUES(school_key,parent_key,'5A','Aanya','Term 1',current_date,
    '[{"subject":"Maths","score":76,"topic":"Fractions"},{"subject":"English","score":92,"topic":"Poetry"}]',teacher_key);
  END IF;
 END LOOP;
END $fixture$;
