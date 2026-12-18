-- ClickHouse schema for SHA v2.0 Analytics Dashboard

CREATE DATABASE IF NOT EXISTS sha_analytics;
USE sha_analytics;

-- Main scans table for read-heavy analytics (offloaded from Postgres)
CREATE TABLE IF NOT EXISTS sha_scans (
    scan_id UUID,
    user_id UUID,
    organization_id Nullable(UUID),
    target String,
    scan_type Enum8('url' = 1, 'email' = 2),
    risk_score Float32,
    status Enum8('safe' = 1, 'suspicious' = 2, 'phishing' = 3),
    threat_category String,
    ml_source String,
    created_at DateTime
) ENGINE = MergeTree()
PARTITION BY toYYYYMM(created_at)
ORDER BY (created_at, status, scan_type);

-- Threat intel cache hit analytics
CREATE TABLE IF NOT EXISTS sha_threat_intel (
    url_hash String,
    vt_malicious Int32,
    gsb_threat Bool,
    collected_at DateTime
) ENGINE = MergeTree()
ORDER BY (collected_at, url_hash);

-- Materialized View for fast dashboard rendering
CREATE MATERIALIZED VIEW IF NOT EXISTS daily_threat_counts
ENGINE = SummingMergeTree()
PARTITION BY toYYYYMM(day)
ORDER BY (day, organization_id, status)
AS SELECT
    toDate(created_at) AS day,
    organization_id,
    status,
    count() AS total_scans,
    avg(risk_score) AS avg_risk
FROM sha_scans
GROUP BY day, organization_id, status;
