-- PostgreSQL initialization script
-- Runs on first container startup

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "vector";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";
CREATE EXTENSION IF NOT EXISTS "btree_gin";

-- Create additional indexes for performance
-- These will be created by Alembic migrations, but we prepare the ground

-- Set default timezone
SET timezone = 'UTC';

-- Create read-only user for analytics (optional)
-- CREATE ROLE devsnippet_readonly NOINHERIT;
-- GRANT CONNECT ON DATABASE devsnippet TO devsnippet_readonly;
-- GRANT USAGE ON SCHEMA public TO devsnippet_readonly;
-- GRANT SELECT ON ALL TABLES IN SCHEMA public TO devsnippet_readonly;
-- ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO devsnippet_readonly;