-- Номер схемы, одна строка: по нему db.migrate() узнаёт базу прошлой версии
CREATE TABLE IF NOT EXISTS schema_version (
    id      INTEGER PRIMARY KEY CHECK (id = 1),
    version INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL DEFAULT ''
);

-- Люди, которым клуб разрешил добавлять ивенты на странице /events
CREATE TABLE IF NOT EXISTS helpers (
    id         INTEGER PRIMARY KEY,
    name       TEXT NOT NULL,
    code_hash  TEXT UNIQUE,                       -- NULL: доступ закрыт
    last_login TEXT                               -- день последнего входа, NULL: ещё не было
);

CREATE TABLE IF NOT EXISTS trips (
    id            TEXT PRIMARY KEY,
    name_hy       TEXT NOT NULL,
    name_ru       TEXT NOT NULL DEFAULT '',
    name_en       TEXT NOT NULL DEFAULT '',
    country       TEXT NOT NULL DEFAULT 'am',
    country_other TEXT NOT NULL DEFAULT '',
    kind          TEXT NOT NULL DEFAULT 'day' CHECK (kind IN ('day', 'trek', 'climb')),
    date_from     TEXT,
    date_to       TEXT,
    height        INTEGER,
    price         INTEGER,
    capacity      INTEGER,                        -- NULL: число мест ещё не известно
    held          INTEGER NOT NULL DEFAULT 0,     -- места, занятые вне сайта
    meet          TEXT NOT NULL DEFAULT '',
    plan          TEXT NOT NULL DEFAULT '',
    pack          TEXT NOT NULL DEFAULT '',       -- что взять кроме обычного, по одной вещи в строке
    image         TEXT NOT NULL DEFAULT '',
    peak          INTEGER NOT NULL DEFAULT 0,     -- показать на рисунке вершин, см. peaks.py
    hidden        INTEGER NOT NULL DEFAULT 0,
    author_id     INTEGER REFERENCES helpers (id) -- NULL: добавил клуб
);

CREATE TABLE IF NOT EXISTS photos (
    id         INTEGER PRIMARY KEY,
    file       TEXT NOT NULL,
    caption_hy TEXT NOT NULL DEFAULT '',
    caption_ru TEXT NOT NULL DEFAULT '',
    caption_en TEXT NOT NULL DEFAULT '',
    position   INTEGER NOT NULL DEFAULT 0
);

-- Новости клуба. На каждом языке есть и заголовок, и текст, или нет ни того ни другого
CREATE TABLE IF NOT EXISTS news (
    id         TEXT PRIMARY KEY,
    title_hy   TEXT NOT NULL DEFAULT '',
    title_ru   TEXT NOT NULL DEFAULT '',
    title_en   TEXT NOT NULL DEFAULT '',
    text_hy    TEXT NOT NULL DEFAULT '',
    text_ru    TEXT NOT NULL DEFAULT '',
    text_en    TEXT NOT NULL DEFAULT '',
    image      TEXT NOT NULL DEFAULT '',
    hidden     INTEGER NOT NULL DEFAULT 0,
    author_id  INTEGER REFERENCES helpers (id),   -- NULL: добавил клуб
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS bookings (
    id         INTEGER PRIMARY KEY,
    code       TEXT NOT NULL UNIQUE,              -- короткий код для сообщений
    token_hash TEXT NOT NULL UNIQUE,              -- отпечаток секрета из личной ссылки посетителя
    trip_id    TEXT NOT NULL REFERENCES trips (id) ON DELETE RESTRICT,
    name       TEXT NOT NULL,
    phone      TEXT NOT NULL,
    seats      INTEGER NOT NULL CHECK (seats > 0),
    first_time INTEGER NOT NULL DEFAULT 0,
    status     TEXT NOT NULL CHECK (status IN ('new', 'ok', 'wait', 'off')),
    paid       INTEGER NOT NULL DEFAULT 0,
    channel    TEXT NOT NULL DEFAULT '',          -- wa, ig или пусто, если добавил клуб
    told       INTEGER NOT NULL DEFAULT 1,        -- 0: клуб ещё не получил письмо, см. letters.py
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE INDEX IF NOT EXISTS bookings_trip ON bookings (trip_id, status);

-- Попытки входа и заявки за последнее время, по ним limits.py останавливает перебор и спам.
-- Адреса посетителя здесь нет, только отпечаток, из которого его не восстановить без ключа сайта
CREATE TABLE IF NOT EXISTS attempts (
    mark  TEXT PRIMARY KEY,
    hits  INTEGER NOT NULL,
    until INTEGER NOT NULL                        -- секунды с 1970 года, потом счёт начинается заново
);
CREATE INDEX IF NOT EXISTS attempts_until ON attempts (until);

-- Файлы в R2, про которые ещё не решено, нужны ли они. На компьютере таблица пустая
CREATE TABLE IF NOT EXISTS loose_files (
    file  TEXT PRIMARY KEY,
    since TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
