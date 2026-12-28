---
description: "Seats, queue, SQLite and migrations"
trigger: glob
globs: "src/aktivup/store.py, src/aktivup/db.py, src/aktivup/schema.sql, src/aktivup/seed.json"
---
# Data

**Seats**

- Booking status: `new` (waiting for the club), `ok` (confirmed), `wait` (queue), `off` (cancelled).
- `new` and `ok` hold seats. `free = capacity - held - seats of new and ok`. `held` is seats taken outside the site.
- `capacity` NULL means the number of seats is not known yet: `free` is None, bookings are accepted.
- No free seats: the booking goes to the queue. Fewer free seats than asked: `NotEnoughSeats`, nothing is saved.
- Reading free seats and writing a booking happen inside one `db.transaction()` (`BEGIN IMMEDIATE`). Otherwise two people can take one seat.
- Moving from `wait` or `off` back to an active status checks the seats again.

**Personal data**

- `store.forget_old()` empties `name` and `phone` of a booking when the setting `keep_days` has passed since the end of the trip, but never earlier than that many days after the request. A trip without a date counts from the request. It runs with the first request of a day and when the setting is saved.
- An empty `phone` means "deleted": pages show the text `erased`, there is nobody to write to, `wait` becomes `off`.
- The current setting works for all requests, old ones too. A trip date moves the deadline: `forms.good_dates` limits dates, helpers cannot edit a past event with requests.
- `PRAGMA secure_delete` is on, otherwise deleted text stays in the file. `migrate()` runs `VACUUM` once for older databases (`user_version` 1). A new table or column with personal data must be added to `FORGET`.

**Backup**

- `backup.py`: the database through the SQLite backup API into memory, then photos. This order matters: a photo added during the copy cannot be in the database without its file.
- The command prints which database it copied: without `--env-file` or `AKTIVUP_DATA` it is another one.
- `secret_key` is not in the zip: together with the password mark from the database it opens `/admin`. After a restore everyone signs in again.
- A copy never goes into `uploads/` or `static/`: the site shows these folders to everyone.
- New files in `instance/` that cannot be made again must be added to `backup.save()`.

**SQLite**

- `isolation_level=None`: transactions are opened only by `db.transaction()`. A single statement needs none.
- The connection lives for one request in `g`. Foreign keys are on, the journal is WAL.
- Values always go through `?`. Only table and column names from the code may be put into the SQL text.
- One query for a list, no query per row. `TRIPS` in `store.py` already counts seats, queue and payments.

**Schema changes**

- Change `schema.sql` and add a step to `db.migrate()`: it must be safe to run twice and must not touch existing data.
- Add a test that opens a database of the previous version.
- A trip with bookings is never deleted, it is hidden.
- `seed.json` fills only an empty database. Editing it does not change a running site.
- "Today" is `store.today()`, Yerevan time. Never `date.today()`: the server may be in another time zone.
