---
description: "Access, CSRF, uploads and personal data"
trigger: glob
globs: "worker/**, src/aktivup/_headers, src/aktivup/.assetsignore, src/aktivup/__init__.py, src/aktivup/views/*.py, src/aktivup/forms.py, src/aktivup/limits.py, src/aktivup/images.py, src/aktivup/bucket.py, src/aktivup/letters.py, src/aktivup/links.py, scripts/return_database.py"
---
# Security

- Every POST form starts with `{{ csrf_field(csrf) }}` from `macros.html`. `create_app` checks it for all routes, there are no exceptions.
- GET never changes data for a visitor. The one exception is the daily `store.forget_old()`.
- `/admin`: `@club_only`. The session stores a mark of the password hash, so a new password logs everyone out.
- `/events`: `@helper_only`. A helper sees and edits only their own events and news (someone else's is 404) and never sees bookings, names or phones.
- Helper codes are stored as a slow hash only and shown once. The session of a helper has the id and a mark of the code signed with the key of the site: a new code or closed access ends it.
- Anyone who has a cookie can read it, the signature only stops changes. No secrets in `session`: `mine` has booking codes, which open nothing without the signature. Never the id of a booking: SQLite gives the id of a deleted one to the next person.
- The cookie `changes` holds only the last version of the site the person was told about. It goes out only with HTML pages: a file with a cookie would not be cached, or worse, cached together with it. An answer can have two `Set-Cookie`, never read only the first.
- Check length, range and allowed values on the server, even if HTML already limits them.
- `limits.check()` protects logins and bookings. A new public form that writes data needs it too. One visitor is an IPv4 address or an IPv6 /64 network, a whole /48 may do ten times more.
- In the Worker the address comes only from `CF-Connecting-IP` of the request, not from `environ`: there `CF_Connecting_IP` has the same name. `prepared` in `worker/entry.py` deletes `X-Forwarded-*`. Never add `ProxyFix` rules or another header there.
- `src/aktivup/.assetsignore` closes everything except `static/`, and in `static/` the photos with faces. `CSP` and the other headers of `static/` are also in `_headers`: change both.
- Redirects use only paths of this site, see `public.language`.
- Uploads are re-encoded to JPEG in `images.py`, in Cloudflare by Images and `bucket.clean`: this removes EXIF with coordinates, comments and anything that is not a picture. Never save the original file or its name. `images.UPLOADED` is the only allowed form of a name: a path from a restored database must not delete a file outside `uploads/`.
- Jinja escapes everything. Do not use `|safe` for data. The text of news goes through `links.linked`, which escapes too. Never call `urlize` directly: a long run of dots freezes it for seconds.
- Names of helpers are for the club only, never on public pages.
- The texts `privacy`, `keep*` and `copies` in `locales/` promise what a booking stores, who sees it and for how long. Change them together with the code, in all three languages.
- Names and phones never go to logs, error pages, URLs or tests. The same for private links `/request/<token>`.
- A letter to the club has no name, no phone and no private link: the site cannot erase it from a mailbox after the promised days. Its links come from the address the club had when it saved the setting, never from the request of a visitor (`Host` can be forged).
- The list of participants and its table are `no-store`. Their addresses must not end with `.csv` or another extension that Cloudflare keeps in its cache by itself.
- A name comes from a visitor: in a table for Excel it goes through `links._cell`, otherwise `=...` would run as a formula. Every cell is in quotes, because Excel splits by the separator of its country, not of our language.
- Names of trips in a letter are one printable line: helpers write them too. At most `letters.MOST` letters an hour, the rest comes later in one.
- After a leak of the club password also check the address for letters in Settings.
- Bank details never go on the site, into texts or into the code: the club sends them in a message. The payment words from the settings are shown only after a request, never on open pages: an old one may have details inside.
- The log gets the pattern of an address, not the address: `log_error` in `__init__.py`.
- werkzeug limits the fields only in forms with files. `prepare()` refuses any other form above 500 KB: two megabytes of `a&a&a` take 85 MB of memory.
- In the Worker a big form is read only from someone signed in, `Site.read` asks before it takes a byte. The name of a file in a form is trusted only if `accept()` has just made it: otherwise one person could name the photo of another and delete it.
- `Keeper` in `worker/entry.py` can bring back old data. It has no address and must not get one.
- A small file can be a huge picture: `MAX_IMAGE_PIXELS` in `images.py` refuses more than 60 megapixels.
- Personal data and photos in a cache outlive a deletion: `s-maxage` of `/uploads/` is one hour.
- `CSP` in `__init__.py` allows own files only. Never add `unsafe-inline` or a foreign host for comfort.
- `Strict-Transport-Security` goes out only with `AKTIVUP_PROXY=1` and over https. Do not add `includeSubDomains` or `preload`: they decide for other sites of the domain.
- Pages with personal data send `X-Robots-Tag: noindex`. Do not name them in `robots.txt`: a search engine that may not open a page never sees `noindex`.
- `broken.html` (error 500) works without the database and shows no details, they are in the log.
