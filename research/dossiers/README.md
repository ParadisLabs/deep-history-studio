# Deep History research dossiers

Live production requires a committed JSON chronology dossier under this directory. Supply its repository-relative path in the manual Phase 3 workflow, for example:

`research/dossiers/2026-11-30-silk-road.json`

Required fields: `topic`, `sources`, `timeline`, `narrator`.

Each source needs a unique `id`, HTTPS `url`, `publisher` and `type` (primary, academic, museum_archive, archive or reputable_reference). Use at least two independent domains and publishers, including at least one primary, academic or archival source. Each timeline event needs a strictly increasing numeric `order`, a `year` or `date` label, an `event` description and at least two independent `source_ids`. Keep historical dates in their appropriate calendar/context; do not normalize BCE dates into modern ISO dates. The narrator object must contain a stable `name` and persona.

The generated chapters must retain source IDs so every historical claim can be traced to the dossier. Clearly label illustrative reconstruction; never present generated stick-figure scenes as archival footage. Synthetic fixtures are watermarked and never publishable.
