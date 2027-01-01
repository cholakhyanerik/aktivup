---
description: "Seats, queue, SQLite and migrations"
trigger: glob
globs: "src/aktivup/store.py, src/aktivup/db.py, src/aktivup/durable.py, src/aktivup/bucket.py, src/aktivup/letters.py, src/aktivup/limits.py, src/aktivup/schema.sql"
---
# Data

**Seats**

- Booking status: `new` (waiting for the club), `ok` (confirmed), `wait` (queue), `off` (cancelled).
- `new` and `ok` hold seats. `free = capacity - held - seats of new and ok`. `held` is seats taken outside the site.
- `capacity` NULL means the number of seats is not known yet: `free` is None, bookings are accepted.
- No free seats: the booking goes to the queue. Fewer free seats than asked: `NotEnoughSeats`, nothing is saved.
- Reading free seats and writing a booking happen inside one function with `@db.atomic`. Otherwise two people can take one seat.
- Moving from `wait` or `off` back to an active status checks the seats again.

**Personal data**

- The data folder is `data_dir()` in `__init__.py`: `AKTIVUP_DATA`, otherwise `~/.aktivup/`. Never inside the project: `save` of the private copy would take names and phones to Google Drive. All clones on a computer share this folder. `instance/` in the project is the place before 1.4.1: a database there opens only while `~/.aktivup/` has none, until AKT-69.
- `store.forget_old()` empties `name` and `phone` of a booking when `keep_days` have passed since the end of the trip, but never earlier than that many days after the request. A trip without a date: the days start one week after the request (`WEEK`), people book a weekly hike in advance. It runs with the first request of a day and when the setting is saved.
- `keep_days`: no row in the settings means `KEEP_DEFAULT`, 2 days, the decision of the club. An empty value means the club chose to delete nothing. In a restore the default of a site that already has trips counts as its current period.
- The date of a trip with requests cannot be removed, only changed: without a date the days would start from the request, and phone numbers would be gone before the hike.
- `forget()` first looks if there is anything to erase and writes only then: a daily write would stop every page on a read-only disk. If it cannot write, the page opens anyway and the next request tries again.
- An empty `phone` means "deleted": pages show the text `erased`, there is nobody to write to, `wait` becomes `off`.
- The current setting works for all requests, old ones too. A trip date moves the deadline: `forms.good_dates` limits dates, helpers cannot edit a past event with requests.
- `PRAGMA secure_delete` is on, otherwise deleted text stays in the file. It is not enough when SQLite moves rows between pages: a copy of a row can stay in the empty part of a page. So `conn.compact()` (`VACUUM`) runs after a step of `migrate()` that changes secrets, after `delete_booking()` and in every backup. Not after `forget()`: measured, nothing stays there. A new table or column with personal data must be added to `forget()`.

**Letters to the club**

- `bookings.told` is 0 while the club does not know about a request or a cancellation made by a visitor. `Letters.deliver()` sends everything with 0, then `store.tell()` sets 1, but only if the status is still the one from the letter. A letter may come twice after a crash, never zero times.
- Everything that changes the status goes through `set_status()`: `told=False` only when a visitor did it.
- Mark a booking by its `code`, never by its id, when there was an `await` in between: SQLite gives the id of a deleted booking to the next one.
- `mail_failed` in the settings is what `mail_stuck()` shows to the club. Letters that wait because of the limit are not a failure.
- A form of the club sends `was`, the status its page showed. If a visitor changed the request since then, nothing is written.
- `mail_hello` in the settings is the address that still waits for its trial letter. `mail_link` and `mail_lang` are written when the club saves the address: the alarm has no request to take them from.
- A corrected address gets what the wrong one missed. Turned on after a pause: old requests are not sent.

**News and photo files**

- A post has both a title and a text in a language, or neither: `forms.news` checks it. So `i18n.written_in(post, "title")` is also the language of the text, and pages never mix two languages.
- The database has one name per photo, `uploads/<id>-<width>x<height>.jpg`. A photo larger than 960 px has a second file with `-s` before `.jpg`, the copy for phones. `images.files(name)` gives both: use it whenever files are deleted or copied. Names of versions before 0.18.0 have no size and no copy.
- `loose_files` in Cloudflare: photos nobody decided about yet. A name gets there before the file goes to R2 and when the club removes a photo, and leaves when `store.unused()` was asked and R2 has answered. The nightly alarm finishes what was interrupted, but only after an hour: a younger one may belong to a form that is being read.
- `store.FILES` lists every column with a photo file. A new one must be added there, otherwise `unused()` deletes a photo that is still needed and `restore()` loses it. It has 4 parts now, and Cloudflare allows 5 in one `UNION`: with a sixth, deleting photos would break only there.
- `save_trip()`, `save_news()`, `save_story()`, `delete_news()` and `delete_photo()` return the file to delete, give it to `images.remove()`. The old file is read inside the transaction: someone else may have changed the photo while the form was open. A repeated event shares the photo with the first one, that is why `unused()` asks the database.

**Text about the club**

- `story_<field>_<lang>` and `story_image` in the settings, only those the club has changed. For the rest `store.story()` gives the texts `cH`, `cP1`, `cP2` from `locales/`: a change of such a key is not seen where the club has its own text.
- An empty `story_text_*` means the club removed this paragraph. `forms.story` compares the form with the saved text: a field changed in one language only is an error, except with `only_here`. A field is filled in all languages or, only `text`, in none.

**Secrets**

- The database never has a secret itself. Tokens of private links are long, `token_hash` is `db.digest()`, a SHA-256. Codes of helpers are short, `code_hash` is `db.slow_digest()` of the SHA-256 (`scrypt`, about 50 ms): count it only at the login, never for every page.
- `store.request_token(code)` counts the token from the booking code with the key of the site. `booking_by_token()` looks for its hash and does not count it again: tokens before 0.19.0 were random, and after a new key old links must work too.
- `store.sign(purpose, value)` is the one place that signs with the key. Every use has its own `purpose`, otherwise a mark of one kind would fit another.

**Counters against spam**

- `attempts`: one row per visitor and action with the number of tries and the end of the period. The period starts with the first try. Old rows go away with the next `limits.check()`.
- The address is never written, only its HMAC with the key of the site.

**Backup and restore**

- `backup.py`: the database through the SQLite backup API into memory, then photos. This order matters: a photo added during the copy cannot be in the database without its file.
- The command prints which database it copied: without `--env-file` or `AKTIVUP_DATA` it is another one.
- `secret_key` is not in the zip: together with the password mark from the database it opens `/admin`. After a restore on a new server everyone signs in again.
- A copy never goes into `uploads/` or `static/`: the site shows these folders to everyone.
- New files in the data folder that cannot be made again must be added to `backup.save()` and `backup.restore()`.
- `restore()` first calls `save()`, then writes photos, then the database in one transaction. Stopped halfway, the old site still works and the added photos are removed. Only files that got into that saved copy are deleted from `uploads/`.
- The database of a copy is opened in memory, so phones never lie in a temporary file. Memory has no WAL: `read()` changes bytes 18 and 19 of the header, as the SQLite documentation of `sqlite3_deserialize` advises.
- `read()` checks everything before anything changes and brings an old copy to the current schema with `db.migrate()`.
- `apply_term()` keeps the current `keep_days` of the site, the one from the copy is only for a new site. Otherwise a wrong copy with a short period would erase names when the restore is undone. Expired names are erased while the copy is still in memory: after the swap they would stay in the `-wal` file of a running site.
- A write of the running site during the restore stops it (`PRAGMA data_version`), otherwise a new booking would be in neither database. `Connection.backup()` waits for a lock forever, so `conn.atomic()` goes first.
- From a zip only `aktivup.db` and photos with names of `images.save` are taken, and only photos the database uses. A database with triggers or views is refused: a new trigger or view in `schema.sql` needs a change in `read()`.
- `secret_key` stays, the old password hash comes back, so old `/admin` sessions work again. The command warns about it before the question.

**Two kinds of database**

- `db.File` is SQLite in a file, `durable.Database` is the Durable Object in Cloudflare. Both have `execute`, `executescript`, `atomic`, `probe`, `compact` and `close`, the site uses nothing else. `compact` does nothing in Cloudflare. `config["DATABASE"]` is a path or a ready `Database`.
- `@db.atomic` on a function: everything it writes is saved or nothing. A `with` block is not possible, the Durable Object opens a transaction only around a function. Do not call one atomic function from another: a file refuses a second `BEGIN`.
- Forbidden in Cloudflare: `BEGIN`, `VACUUM`, `PRAGMA user_version`, `secure_delete` and `busy_timeout`. `PRAGMA table_info` and `RETURNING` work, there is no `lastrowid`.
- Cloudflare stores `True` as the text `'true'`, which is false for SQLite: a hidden trip would be visible. `durable.py` turns it into 1. Whole numbers arrive as floats, a column of type `INTEGER` makes them whole again, a `TEXT` column would keep `5.0`.
- Every error of the database is a `sqlite3.Error` in both.

**SQLite in a file**

- `isolation_level=None`: transactions are opened only by `atomic()`. A single statement needs none.
- The connection lives for one request in `g`. Foreign keys are on, the journal is WAL.
- `BEGIN IMMEDIATE` on a read-only file gives no error, SQLite silently opens a reading transaction. To find out if writing works, write: see `db.probe()`.
- On Linux `-wal` and `-shm` get the permissions of the database file. After a read-only disk or a wrong `chmod` fix all three files, not only `aktivup.db`.
- Values always go through `?`. Only table and column names from the code may be put into the SQL text.
- One query for a list, no query per row. `TRIPS` in `store.py` already counts seats, queue and payments.

**Schema changes**

- Change `schema.sql` and add a step to `db.migrate()`: it must be safe to run twice and must not touch existing data.
- Add a test that opens a database of the previous version.
- A step needs a database that can be written: on a read-only disk only a database of the current version starts.
- A trip with bookings is never deleted, it is hidden.
- A new database is empty, only `db.CONTACTS` is written. Never put sample trips or photos into the code: the club fills the site itself. Tests have theirs in `conftest.fill`.
- `drop_samples()` is the one step of `migrate()` that deletes: the sample trips of versions before 0.13.0, only while the version is below 2. A row must equal the sample in every field (`SAMPLES` are fingerprints) and have no bookings. Never make this looser: one changed field is work of the club.
- The version is in the table `schema_version`, until 0.17.0 it was in `PRAGMA user_version`. `db.VERSION` is 7 now, the next step takes 8. A new database gets the current version at once and skips all steps.
- A step runs inside `conn.atomic()` and reads the version and the columns again there: another process may have done it while this one waited.
- Steps up to 5 are for files only. From 6 on a step must also work in the Durable Object.
- "Today" is `store.today()`, Yerevan time. Never `date.today()`: the server may be in another time zone.
