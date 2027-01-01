-- =============================================================================
-- Taiwan Pulse（台灣即時玩樂雷達）資料庫 Schema DDL
-- 與 backend/app/db/models.py 完全同步
-- 適用：SQLite（初期 MVP）；切換 PostgreSQL / Supabase 時由 SQLAlchemy 自動對應
-- （INTEGER PRIMARY KEY AUTOINCREMENT -> SERIAL / IDENTITY, JSON -> JSONB/JSON）
-- =============================================================================

PRAGMA foreign_keys = ON;

-- 1. 市集即時資訊
CREATE TABLE IF NOT EXISTS markets (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    name                VARCHAR(255) NOT NULL,
    region              VARCHAR(10)  NOT NULL,
    city                VARCHAR(20)  NOT NULL,
    district            VARCHAR(30),
    location_name       VARCHAR(255),
    address             VARCHAR(500),
    latitude            FLOAT,
    longitude           FLOAT,
    start_date          DATE,
    end_date            DATE,
    time_info           VARCHAR(120),
    organizer           VARCHAR(200),
    is_weekend_holiday  BOOLEAN      NOT NULL DEFAULT 0,
    summary             VARCHAR(255),
    tags                JSON         NOT NULL DEFAULT '[]',
    image_url           TEXT,
    source_name         VARCHAR(64)  NOT NULL,
    source_id           VARCHAR(128),
    source_url          TEXT,
    is_active           BOOLEAN      NOT NULL DEFAULT 1,
    content_hash        VARCHAR(64)  NOT NULL UNIQUE,
    created_at          DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_markets_region_city_active ON markets (region, city, is_active);
CREATE INDEX IF NOT EXISTS idx_markets_active_dates       ON markets (is_active, start_date, end_date);

-- 2. 臨時活動 / 快閃店
CREATE TABLE IF NOT EXISTS events (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    name                  VARCHAR(255) NOT NULL,
    region                VARCHAR(10)  NOT NULL,
    city                  VARCHAR(20)  NOT NULL,
    district              VARCHAR(30),
    location_name         VARCHAR(255),
    address               VARCHAR(500),
    latitude              FLOAT,
    longitude             FLOAT,
    start_date            DATE,
    end_date              DATE,
    time_info             VARCHAR(120),
    requires_registration BOOLEAN      NOT NULL DEFAULT 0,
    ticket_info           VARCHAR(255),
    target_audience       VARCHAR(120),
    organizer             VARCHAR(200),
    is_weekend_holiday    BOOLEAN      NOT NULL DEFAULT 0,
    summary               VARCHAR(255),
    tags                  JSON         NOT NULL DEFAULT '[]',
    image_url             TEXT,
    source_name           VARCHAR(64)  NOT NULL,
    source_id             VARCHAR(128),
    source_url            TEXT,
    is_active             BOOLEAN      NOT NULL DEFAULT 1,
    content_hash          VARCHAR(64)  NOT NULL UNIQUE,
    created_at            DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at            DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_events_region_city_active ON events (region, city, is_active);
CREATE INDEX IF NOT EXISTS idx_events_active_dates       ON events (is_active, start_date, end_date);

-- 3. 風景景點
CREATE TABLE IF NOT EXISTS attractions (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    name                VARCHAR(255) NOT NULL,
    region              VARCHAR(10)  NOT NULL,
    city                VARCHAR(20)  NOT NULL,
    district            VARCHAR(30),
    location_name       VARCHAR(255),
    address             VARCHAR(500),
    latitude            FLOAT,
    longitude           FLOAT,
    opening_hours       TEXT,
    ticket_info         TEXT,
    seasonal_highlights TEXT,
    notes               TEXT,
    summary             VARCHAR(255),
    tags                JSON         NOT NULL DEFAULT '[]',
    image_url           TEXT,
    source_name         VARCHAR(64)  NOT NULL,
    source_id           VARCHAR(128),
    source_url          TEXT,
    is_active           BOOLEAN      NOT NULL DEFAULT 1,
    content_hash        VARCHAR(64)  NOT NULL UNIQUE,
    created_at          DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_attractions_region_city_active ON attractions (region, city, is_active);

-- 4. 親子飯店
CREATE TABLE IF NOT EXISTS family_hotels (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    name                 VARCHAR(255) NOT NULL,
    region               VARCHAR(10)  NOT NULL,
    city                 VARCHAR(20)  NOT NULL,
    district             VARCHAR(30),
    location_name        VARCHAR(255),
    address              VARCHAR(500),
    latitude             FLOAT,
    longitude            FLOAT,
    family_facility_tags JSON         NOT NULL DEFAULT '[]',
    price_range          VARCHAR(100),
    min_price            INTEGER,
    max_price            INTEGER,
    booking_url          TEXT,
    phone                VARCHAR(50),
    summary              VARCHAR(255),
    tags                 JSON         NOT NULL DEFAULT '[]',
    image_url            TEXT,
    source_name          VARCHAR(64)  NOT NULL,
    source_id            VARCHAR(128),
    source_url           TEXT,
    is_active            BOOLEAN      NOT NULL DEFAULT 1,
    content_hash         VARCHAR(64)  NOT NULL UNIQUE,
    created_at           DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at           DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_family_hotels_region_city_active ON family_hotels (region, city, is_active);

-- 5. 餐廳及小吃美食
CREATE TABLE IF NOT EXISTS restaurants (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    name              VARCHAR(255) NOT NULL,
    region            VARCHAR(10)  NOT NULL,
    city              VARCHAR(20)  NOT NULL,
    district          VARCHAR(30),
    location_name     VARCHAR(255),
    address           VARCHAR(500),
    latitude          FLOAT,
    longitude         FLOAT,
    cuisine_type      VARCHAR(100),
    opening_hours     TEXT,
    signature_dishes  JSON         NOT NULL DEFAULT '[]',
    map_url           TEXT,
    phone             VARCHAR(50),
    summary           VARCHAR(255),
    tags              JSON         NOT NULL DEFAULT '[]',
    image_url         TEXT,
    source_name       VARCHAR(64)  NOT NULL,
    source_id         VARCHAR(128),
    source_url        TEXT,
    is_active         BOOLEAN      NOT NULL DEFAULT 1,
    content_hash      VARCHAR(64)  NOT NULL UNIQUE,
    created_at        DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at        DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_restaurants_region_city_active ON restaurants (region, city, is_active);

-- 5.5 露營營區（交通部觀光署合法露營場資料）
CREATE TABLE IF NOT EXISTS campgrounds (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    name               VARCHAR(255) NOT NULL,
    region             VARCHAR(10)  NOT NULL,
    city               VARCHAR(20)  NOT NULL,
    district           VARCHAR(30),
    location_name      VARCHAR(255),
    address            VARCHAR(500),
    latitude           FLOAT,
    longitude          FLOAT,
    operating_status   VARCHAR(50),
    legal_status       VARCHAR(100),
    in_indigenous_area BOOLEAN      NOT NULL DEFAULT 0,
    established_info   VARCHAR(255),
    map_url            TEXT,
    phone              VARCHAR(60),
    summary            VARCHAR(255),
    tags               JSON         NOT NULL DEFAULT '[]',
    image_url          TEXT,
    source_name        VARCHAR(64)  NOT NULL,
    source_id          VARCHAR(128),
    source_url         TEXT,
    is_active          BOOLEAN      NOT NULL DEFAULT 1,
    content_hash       VARCHAR(64)  NOT NULL UNIQUE,
    created_at         DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at         DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_campgrounds_region_city_active ON campgrounds (region, city, is_active);

-- 6. LINE 訂閱設定（預留表）
CREATE TABLE IF NOT EXISTS line_subscriptions (
    line_user_id       VARCHAR(64) PRIMARY KEY,
    subscribed_regions JSON        NOT NULL DEFAULT '[]',
    subscribed_cities  JSON        NOT NULL DEFAULT '[]',
    is_active          BOOLEAN     NOT NULL DEFAULT 1,
    created_at         DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at         DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_line_subscriptions_active ON line_subscriptions (is_active);

-- 7. 爬蟲執行紀錄表
CREATE TABLE IF NOT EXISTS crawler_logs (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    source_name    VARCHAR(100) NOT NULL,
    status         VARCHAR(20)  NOT NULL CHECK (status IN ('success', 'failed', 'skipped')),
    items_fetched  INTEGER      NOT NULL DEFAULT 0,
    items_inserted INTEGER      NOT NULL DEFAULT 0,
    items_updated  INTEGER      NOT NULL DEFAULT 0,
    error_message  TEXT,
    executed_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_crawler_logs_source_executed ON crawler_logs (source_name, executed_at);

-- 8. 政府行政機關辦公日曆表（週末與國定連假標記輔助表）
CREATE TABLE IF NOT EXISTS holiday_calendar (
    calendar_date DATE         PRIMARY KEY,
    is_holiday    BOOLEAN      NOT NULL DEFAULT 0,
    holiday_name  VARCHAR(100),
    day_of_week   VARCHAR(10),
    description   VARCHAR(255),
    updated_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_holiday_calendar_is_holiday ON holiday_calendar (is_holiday, calendar_date);
