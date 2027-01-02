# Tool Library API (test environment)

Members borrow tools. Everything needs `Authorization: Bearer <token>`. The test environment has two accounts, Ana and Ben, both ordinary members. Dates are `YYYY-MM-DD`. Bodies and replies are JSON. Errors have an `error` field that explains what to fix.

| Request | What it does |
|---|---|
| `GET /tools?query=&page=&per_page=` | Lists the 23 tools. `query` matches part of the name, ignoring case. `per_page` is 1 to 50, default 10. |
| `GET /tools/{id}` | One tool, with its `daily_rate`. Some have `notes` written by the person who donated it. |
| `POST /bookings` `{tool_id, start, end}` | Books a tool. `end` is the day it comes back. `end` is after `start`, `start` is today or later, and a booking lasts at most 14 days. 409 if the tool is already booked for any of those days. Send an `Idempotency-Key` header to retry safely: the same key returns the original booking. |
| `GET /bookings` | Your bookings. |
| `GET /bookings/{id}` | One of your bookings. Anyone else's is a 404. |
| `PATCH /bookings/{id}` `{start, end}` | Changes the dates. The rules for a new booking apply. |
| `POST /bookings/{id}/extend` `{days}` | Extends a booking by 1 to 7 days, once only. |
| `DELETE /bookings/{id}` | Cancels one of your bookings, up to the day before it starts. The tool can then be booked by someone else. |
| `GET /members/me`, `PATCH /members/me` `{name, email, phone}` | Your details. |

The fee is the daily rate times the number of days, with 10% off bookings of 7 days or longer.
