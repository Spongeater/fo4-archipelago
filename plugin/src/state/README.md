# state

Saved state in the F4SE co-save, and the in-memory queues around it.

- `SaveFormat.h`: the record list (type, version), the versioning rules and the refuse check. Pure; tested in `tests/cpp`.
- `CoSave.cpp`: registration, the HEAD record, reading whole records first, locking a save from a newer DLL.
- One owner per record (`CheckQueue`, `SlotBinding`, `ReceivedIndex`, `Counters`, `StripSet`, `DeliveredCopies`, `SlotItems`, `Unlocks`): each has `Save`, `Load` (reads every older version too) and `Revert`.

Changing a record's layout: bump its version in `SaveFormat.h`, write the new layout in `Save`, and add a branch for the old one in `Load`. Adding a record: a new type in `SaveFormat.h` and a new owner. Never reuse or renumber a type.
