# Sonicprobe 0.3.67

SQLite connections using `timeout_ms` now work on Python 3.15, which requires
connection options such as `timeout` to be passed by keyword. This also fixes
consumers that use the default SQLite adapter with a configured timeout,
including HTTPdis authentication stores.

Timeouts remain expressed in milliseconds. Existing default database creation,
in-memory databases, explicit file modes and compatibility with older supported
Python versions are unchanged. Applications do not need to change their SQLite
connection URIs.
