-- ============================================================================
-- EAS 550 Phase 3: Least-Privilege Read-Only Role for FastAPI Analytical Service
-- Note: In production (Neon/Render/Supabase), immediately rotate password via:
--   ALTER ROLE olist_reader WITH PASSWORD '<strong-generated-secret>';
-- ============================================================================

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'olist_reader') THEN
        CREATE ROLE olist_reader LOGIN PASSWORD 'changeme_readonly';
    END IF;
END
$$;

REVOKE ALL ON SCHEMA public FROM olist_reader;
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM olist_reader;

REVOKE ALL ON SCHEMA analytics_staging FROM olist_reader;
REVOKE ALL ON ALL TABLES IN SCHEMA analytics_staging FROM olist_reader;

GRANT USAGE ON SCHEMA analytics_marts TO olist_reader;
REVOKE ALL ON ALL TABLES IN SCHEMA analytics_marts FROM olist_reader;

GRANT SELECT ON
analytics_marts.fct_order_items,
analytics_marts.dim_products,
analytics_marts.dim_sellers,
analytics_marts.dim_customers,
analytics_marts.dim_date
TO olist_reader;
