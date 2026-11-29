<!-- Read by: the app, which adds up each row's cost cell as credits when it ends in "cr", "credit" or "credits" (the last number before the word is the cost; "about" marks an estimate, a leading "+" a refund; a cell with neither counts as unpriced); the film record and the cost line on the Release page (with the Higgsfield account's transactions, Flow v3.4 - 12 Release, step 15) are added up from it by hand.
     Described in: Flow v3.4 - 0 Standing rules (log every paid job the moment it is submitted, a blocked job at 0; a job made without a quote names its standing word as the go) and Flow v3.4 - 13 Services and costs (units, rates, how to quote). -->
# Spend: <Film>

| date | stage | service | job id | units | rate | cost | version or take | purpose | the user's go |
|---|---|---|---|---|---|---|---|---|---|
| <YYYY-MM-DD> | 2 Characters | Higgsfield · soul_cinematic 2k, 3:4 | <n> jobs (cast/<CID>-<name>/r<n>/prompts.json) | 20 images | 0.12 cr | 2.4 cr | <CID> r<n> | <CID> faces, round <n> | the script lock |
| <YYYY-MM-DD> | 7 Takes | Higgsfield · seedance_2_5 omni_reference, 480p draft | <job id> | <n> s | 3 cr | <3 × n> cr | <G> prompt v<N>, take <n> | <G>, first pass | "<the user's go, in their words>" |
| <YYYY-MM-DD> | 7 Takes | Higgsfield · seedance_2_5 omni_reference, 480p draft | <job id> | <n> s | 3 cr | 0 (blocked: nsfw or ip_detected) | <G> prompt v<N>, take <n> | the same generation, retried as take <n+1> | "<the same go>" |
| <YYYY-MM-DD> | 8 Redos | Higgsfield · seedream_5_5 edit, 2k | <job id> | 1 image | <credits a still> cr | <credits> cr | FIX-<name> refs | <a sheet variant, a repainted view or a prop state the redo needs> | the user's standing word (small paid still: no quote, no go) |
| <YYYY-MM-DD> | 8 Redos | Higgsfield · seedance_2_5 omni_reference, 480p draft | <job id> | <n> s | 3 cr | <3 × n> cr | FIX-<name> prompt v<N>, take <n> | <the redo the user asked for> | "<the user's ask, in their words>" (asked for and agreed: no go card) |
| <YYYY-MM-DD> | 10 Finish | Higgsfield · seedance_2_5 finalize, 1080p | <job id> | <n> s | 16 cr | <16 × n> cr | <G> take <n> | the 1080p of <G> | "<the user's say-so>" |
