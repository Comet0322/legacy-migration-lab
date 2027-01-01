CREATE PROCEDURE public.list_due(IN batch text, IN at_time timestamptz, OUT items jsonb)
LANGUAGE SQL SECURITY INVOKER AS $$
  SELECT coalesce(jsonb_agg(jsonb_build_object(
    'item_id', i.id, 'held', i.held, 'bin', i.bin,
    'due', to_char(i.due AT TIME ZONE 'UTC','YYYY-MM-DD"T"HH24:MI:SS"Z"'))
    ORDER BY i.id), '[]'::jsonb)
  FROM public.items i WHERE i.batch = $1 AND i.due <= $2
$$;
REVOKE ALL ON PROCEDURE public.list_due(text,timestamptz) FROM public;
GRANT EXECUTE ON PROCEDURE public.list_due(text,timestamptz) TO snapshot_reader;
