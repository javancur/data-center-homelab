DO $$
BEGIN
  EXECUTE format('CREATE ROLE lab_reader LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD %L',
                 trim(pg_read_file('/run/secrets/app_password')));
END $$;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO lab_reader;
GRANT SELECT ON asset, maintenance TO lab_reader;
