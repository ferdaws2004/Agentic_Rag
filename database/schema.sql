CREATE TABLE regions (
    region_id   INTEGER PRIMARY KEY,
    name        TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL
);

CREATE TABLE destinations (
    destination_id INTEGER PRIMARY KEY,
    name           TEXT NOT NULL UNIQUE,
    type           TEXT NOT NULL CHECK (type IN ('city', 'archaeological site', 'village', 'island', 'oasis', 'nature')),
    description    TEXT NOT NULL,
    unesco_year    INTEGER,          -- NULL = not a World Heritage site
    region_id      INTEGER NOT NULL,
    FOREIGN KEY (region_id) REFERENCES regions (region_id)
);

CREATE TABLE activities (
    activity_id    INTEGER PRIMARY KEY,
    name           TEXT NOT NULL,
    category       TEXT NOT NULL CHECK (category IN ('culture', 'adventure', 'beach', 'family')),
    description    TEXT NOT NULL,
    destination_id INTEGER NOT NULL,
    FOREIGN KEY (destination_id) REFERENCES destinations (destination_id)
);
