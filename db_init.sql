-- Run against the postgres database if you want to create tables with custom types
CREATE TABLE IF NOT EXISTS records (
  id SERIAL PRIMARY KEY,
  name TEXT,
  phones TEXT,
  emails TEXT,
  car_plate TEXT,
  vin TEXT,
  socials TEXT,
  notes TEXT
);
