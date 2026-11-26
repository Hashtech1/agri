-- =====================================================================================================================
--  STEP 1 (run once): create a database user and an empty database for the system.
--
--  In pgAdmin: connect to your server as "postgres", open Query Tool on the "postgres" database, paste this, Execute.
--  CHANGE THE PASSWORD BELOW FIRST. Use at least 12 characters. Avoid the characters  @ : / ? #  (they need
--  special handling in the connection address).
-- =====================================================================================================================

create role agri_app login password 'CHANGE_ME_to_a_strong_password';

-- The system's own database. The agri_app user owns it, so it can create and use every table.
create database agri_db owner agri_app encoding 'UTF8';

-- Next: open a Query Tool on the NEW database (agri_db) and run database/schema.sql
