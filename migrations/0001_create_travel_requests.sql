CREATE TABLE IF NOT EXISTS travel_requests (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  full_name TEXT NOT NULL,
  phone TEXT NOT NULL,
  email TEXT,
  trip_type TEXT NOT NULL,
  destination TEXT,
  travel_date TEXT,
  travelers INTEGER NOT NULL,
  budget TEXT,
  notes TEXT,
  status TEXT NOT NULL DEFAULT 'جديد',
  created_at TEXT NOT NULL
);
