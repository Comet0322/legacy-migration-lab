BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
SET LOCAL statement_timeout = '3s';
SELECT json_build_array(current_user, current_setting('transaction_read_only'),
  current_setting('transaction_isolation'), current_setting('server_version_num'),
  has_table_privilege(current_user,'items','INSERT,UPDATE,DELETE,TRUNCATE'),
  has_table_privilege(current_user,'items','SELECT'));
SELECT to_json(prosrc) FROM pg_proc WHERE oid='public.list_due(text,timestamptz)'::regprocedure;
CALL public.list_due('normal', :'clock', NULL);
CALL public.list_due('empty', :'clock', NULL);
CALL public.list_due('boundary', :'clock', NULL);
CALL public.list_due('multi', :'clock', NULL);
COMMIT;
