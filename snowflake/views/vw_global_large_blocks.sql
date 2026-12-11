-- ==============================================================================
-- View: ANALYTICS.VW_GLOBAL_LARGE_BLOCKS_PRD
-- Purpose: Unifies US and Canadian Large Block Commercial Real Estate data
-- Target Reporting: ThoughtSpot Global Large Blocks Liveboard
-- Reference Ticket: AYDP-2022
-- ==============================================================================

CREATE OR REPLACE VIEW EDW_PROD.ANALYTICS.VW_GLOBAL_LARGE_BLOCKS_PRD AS
WITH us_large_blocks AS (
    SELECT 
        PROPERTY_ID,
        PROPERTY_NAME,
        MARKET_NAME,
        METRO_BOUNDARY_ID,
        'US' AS COUNTRY_CODE,
        TRANSACTION_DATE,
        AVAILABLE_SQFT,
        TI_PSF,
        FREE_RENT_MONTHS
    FROM EDW_PROD.RAW.US_HISTORIC_LARGE_BLOCKS_PRD
),

ca_large_blocks AS (
    -- Canadian Data Integration (Stakeholder requirement for AYDP-2022)
    SELECT 
        PROPERTY_ID,
        PROPERTY_NAME,
        MARKET_NAME,
        METRO_BOUNDARY_ID,
        'CA' AS COUNTRY_CODE,
        TRANSACTION_DATE,
        AVAILABLE_SQFT,
        TI_PSF,
        FREE_RENT_MONTHS
    FROM EDW_PROD.RAW.CA_HISTORIC_LARGE_BLOCKS_PRD
),

combined_blocks AS (
    SELECT * FROM us_large_blocks
    UNION ALL
    SELECT * FROM ca_large_blocks
)

SELECT 
    PROPERTY_ID,
    PROPERTY_NAME,
    MARKET_NAME,
    METRO_BOUNDARY_ID,
    COUNTRY_CODE,
    TRANSACTION_DATE,
    COALESCE(AVAILABLE_SQFT, 0) AS AVAILABLE_SQFT,
    -- Prevent null-division errors in ThoughtSpot formulas
    COALESCE(TI_PSF, 0) AS TI_PSF,
    COALESCE(FREE_RENT_MONTHS, 0) AS FREE_RENT_MONTHS,
    CURRENT_TIMESTAMP() AS DW_LAST_UPDATED_AT
FROM combined_blocks;
