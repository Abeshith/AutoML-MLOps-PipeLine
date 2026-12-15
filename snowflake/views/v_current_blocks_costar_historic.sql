-- ==============================================================================
-- View: ANALYTICS.V_CURRENT_BLOCKS_COSTAR_HISTORIC
-- Purpose: Unifies US and Canadian CoStar Historic Large Blocks for ThoughtSpot
-- Reference Ticket: AYDP-2022
-- Requested By: Thomas Forr (Avison Young - CA)
-- Target Liveboard: Global Large Blocks Pinboard
-- ==============================================================================

CREATE OR REPLACE VIEW EDW_PROD.ANALYTICS.V_CURRENT_BLOCKS_COSTAR_HISTORIC AS
WITH us_costar_blocks AS (
    SELECT 
        PROPERTY_ID,
        PROPERTY_NAME,
        MARKET_NAME,
        SUBMARKET_NAME,
        METRO_BOUNDARY_ID,
        'US' AS COUNTRY_CODE,
        TRANSACTION_DATE,
        AVAILABLE_SQFT,
        TI_PSF,
        FREE_RENT_MONTHS,
        IS_ACTIVE_BLOCK
    FROM EDW_PROD.RAW.US_CURRENT_BLOCKS_COSTAR_HISTORIC
),

ca_costar_blocks AS (
    -- Canadian Market Integration: Resolves active blocker for AYDP-2022
    SELECT 
        PROPERTY_ID,
        PROPERTY_NAME,
        MARKET_NAME,
        SUBMARKET_NAME,
        METRO_BOUNDARY_ID,
        'CA' AS COUNTRY_CODE,
        TRANSACTION_DATE,
        AVAILABLE_SQFT,
        TI_PSF,
        FREE_RENT_MONTHS,
        IS_ACTIVE_BLOCK
    FROM EDW_PROD.RAW.CA_CURRENT_BLOCKS_COSTAR_HISTORIC
),

combined_blocks AS (
    SELECT * FROM us_costar_blocks
    UNION ALL
    SELECT * FROM ca_costar_blocks
)

SELECT 
    PROPERTY_ID,
    PROPERTY_NAME,
    MARKET_NAME,
    SUBMARKET_NAME,
    METRO_BOUNDARY_ID,
    COUNTRY_CODE,
    TRANSACTION_DATE,
    COALESCE(AVAILABLE_SQFT, 0) AS AVAILABLE_SQFT,
    -- Prevent null-division and calculation errors on ThoughtSpot KPI tiles
    COALESCE(TI_PSF, 0) AS TI_PSF,
    COALESCE(FREE_RENT_MONTHS, 0) AS FREE_RENT_MONTHS,
    IS_ACTIVE_BLOCK,
    CURRENT_TIMESTAMP() AS DW_LAST_UPDATED_AT
FROM combined_blocks;
