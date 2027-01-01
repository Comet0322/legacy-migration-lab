CREATE ROLE snapshot_reader LOGIN;
ALTER ROLE snapshot_reader SET default_transaction_read_only = on;
REVOKE CREATE, TEMP ON DATABASE warehouse FROM PUBLIC;
CREATE TABLE items (
  id integer PRIMARY KEY, batch text NOT NULL, held boolean NOT NULL,
  bin text, due timestamptz NOT NULL
);
GRANT SELECT ON items TO snapshot_reader;
-- Seed 42, explicit rows in deliberately unsorted order
INSERT INTO items VALUES
 (42,'normal',false,'A','2024-12-31 23:59:59Z'),
 (43,'empty',false,'B','2025-01-01 00:00:01Z'),
 (44,'boundary',false,NULL,'2025-01-01 00:00:00Z'),
 (49,'multi',true,'B','2024-12-30 00:00:00Z'),
 (45,'multi',false,NULL,'2024-12-31 12:00:00Z'),
 (47,'multi',false,'C','2024-12-31 13:00:00Z');
