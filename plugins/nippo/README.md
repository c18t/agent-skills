# nippo

Skills for writing the daily nippo that the [nippo](https://github.com/c18t/nippo) site publishes.

## Skills

### `write-nippo`

Collects the day's activity from connected tools (Calendar, Todoist, GitHub, Notion, past Claude chats, Gmail, and
Drive), asks the user a few questions to fill what the tools cannot see, and drafts the nippo in the existing
Markdown format. After the user has reviewed the draft, it saves the file as `nippo/<YYYY>/<YYYYMM>/<YYYY-MM-DD>.md`
in Google Drive, where the nippo build picks it up.

Saving a nippo publishes it on the next scheduled build, so the skill never saves without the user's explicit OK.
It does not write posts for other services or post anywhere.
