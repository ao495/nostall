# Mini Daemon v02.1 Fixed

Fixed scope:
- atomic state write (tmp -> replace)
- recover state from mini_daemon_log on corruption
- strict version check (fallback to log)
- recovered_from_log flag

Out of scope:
- Gate decision
- auto fix
- external connection
- local model call
