# Decisions
1. Rules live in YAML (data/rules/india_rules.yaml) so non-engineers can edit checklists.
2. Claim checks without retrieved evidence emit `cannot_verify`, never a verdict; scored at half penalty.
3. Score sub-scores start at 100 and lose points per flag; formula shown in the UI.
4. Units canonicalised: mAh, W, g, ml, GB.
5. The same issue on several listings is merged into one flag (`merge_flags`) and counts once in the score.
6. Live product pages are read by Olostep (LLM extraction to the `Listing` schema); the rules engine stays deterministic. A single page has no price history, so discount checks say "cannot verify".
7. API keys live only in `backend/.env` (git-ignored), never in code.
8. Milestones (b)-(f) pending.
