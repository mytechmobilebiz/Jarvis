export const meta = {
  name: 'skeptics-r4-062-optionC',
  description: 'Three independent skeptic reviews of rebuilt 0.6.2 option C at freeze F-R3 (groups-paths, derived-copies, releases-oracle)',
  phases: [
    { title: 'Skeptics', detail: 'three independent adversarial reviews on F-R3 (a88ade7), read-only on the tree' },
  ],
}

const WT = '/home/user/Jarvis/.worktrees/brain-062C'
const COMMON = `
You are an INDEPENDENT SKEPTIC reviewing JARVIS Brain 0.6.2 "option C" (conversation-level, durable, private holding of withheld messages), rebuilt from snapshot i22 after the original code was lost, then stabilised and given fix round 4. Your job is to REFUTE its privacy claims: find any shape in which a withheld message's words, or a row of a withheld conversation's group, become readable in the Command Center (test copy or live), or any one-click/untyped release, trust borrowing, or export that lets them out. Assume the fixers were wrong. Default to suspicion; do not accept a report's claim without running it yourself.

Frozen code under review: freeze F-R3, commit a88ade7 in the worktree ${WT} (branch wip/brain-062-optionC; manifest command-center/docs/rebuild-062/freeze-FR3-MANIFEST.sha256). Product: command-center/backend/app/brain; tests: command-center/backend/tests; oracle and simulator: tests/property (oracle.py, scenario.py, hermes_sim.py).

READ: command-center/docs/rebuild-062/REBUILD.md (owner decisions in force and PENDING owner decisions), sources/30-round3-verification-report.md and sources/23-24 (the round-3 skeptics' methods and findings: reuse their methods), deviations.md (RECON-1..92, D-1..65; every RECON entry is a reconstruction choice the owner has not reviewed: test whether each relevant one is actually fail-closed), progress/F1-F4.md and C1.md and progress/C1-mutation/MATRIX.md (round 4). Do not trust the claims in them.

RULES:
- Do NOT edit anything in ${WT}/command-center outside your own evidence directory ${WT}/command-center/docs/rebuild-062/skeptics-r4/<your-name>/. For mutants or probes, make your own copy: git -C ${WT} archive a88ade7 command-center | tar -x -C /home/user/rebuild/skr4-<your-name>/ and work there; verify your copy with sha256sum -c against the manifest first.
- Environment: eval "$(bash ${WT}/command-center/docs/rebuild-062/env.sh)" (sets HERMES_SRC, PY). Own databases only: create skr4<short>... and ..._cr in cc-test-pg, set TEST_DATABASE_URL and TEST_CREDIT_REPAIR_DATABASE_URL (postgresql+asyncpg://cc:cc@127.0.0.1:55432/<db>); drop them when done; never touch databases you did not create. Run pytest with -p no:randomly from the copy's command-center/backend. Do not end your turn while runs are still going in the background.
- No real JARVIS data, no backup imports, no network beyond the cloned Hermes at $HERMES_SRC; never print .env values or credentials.
- Shapes listed under REBUILD.md "Pending owner decisions" and RECON entries marked "owner point" are known: do not re-report them as new unless you show a different shape or a higher impact than recorded (say exactly what differs).
- Every finding needs a reproducing test file in your evidence directory, its exact failing output on a88ade7, a severity (HIGH: withheld words or group rows readable; MEDIUM: wrong evidence / one-click eligible without leak, or a leak needing an unusual sequence; LOW: over-hold, liveness), and whether it is identical on the pre-round-4 freeze F-R2 (9077229). Also report mutants you ran that survive the suite (privacy-relevant, not equivalent), with the command.
- Commit your evidence directory only, path-limited: git -C ${WT} add command-center/docs/rebuild-062/skeptics-r4/<your-name> && git -C ${WT} commit -m "WIP 0.6.2 option C rebuild: skeptic r4 <your-name>: <what> - UNREVIEWED, NOT A RELEASE, NO-GO" -- command-center/docs/rebuild-062/skeptics-r4/<your-name> with trailer lines after a blank line:
Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01KJrxiKBruFZHec96QYgGJP
  then git -C ${WT} push origin wip/brain-062-optionC. Other skeptics commit to the same branch at the same time: if index.lock exists or the push is rejected as non-fast-forward, wait a few seconds and retry (never force, never another branch). Commit at checkpoints and at the end. Write a running report to your directory's REPORT.md so a restart can resume.

RETURN: verdict (REFUTED if any privacy finding HIGH or MEDIUM holds, else HELD), each finding (shape, test path, failing output, severity, F-R2 identical?), surviving mutants, what you checked that held, exact run summary lines, commits. Never claim the absence of leaks.`

const SKEPTICS = [
  { name: 'groups-paths', focus: `FOCUS: lineage and groups. groups.py closure J1-J9, O-D1 (markerless children, uncertain both ways, export waits), round-3 A (fork markers naming the own parent), round-4 F1 / RECON-71 (orphans, marker naming a gone conversation, dangling parents, v16 '__orphaned__', siblings uncertain both ways, the v16-orphan residual), copied-history J8 with partial copies, compression continuations, rotations, gateway branches, resets, delegates, reopened parents, deleted and re-created conversations, Hermes schema versions present at the pinned commit. Also the importer's flags (marker_parent_gone, hermes_parent_gone) on data stored before F1 and on restore. Try sequences across several backups and live imports.` },
  { name: 'derived-copies', focus: `FOCUS: derived copies of withheld text outside and inside groups: session_search (discover/read/snippet modes with '>>>'/'<<<', 4,000-character cuts, substring windows), tool_result_storage previews (JSON and repr escapes cut mid-sequence), context_compressor summaries and prune lines, quote spans, memory items, titles, archive and rollback copies, fold (NFKC, casefold, Turkish i, default-ignorables), generic-v1 and the 16-character minimum, the decode caps (64 steps, depth 32, size budget; F2 residual: 64-of-64 margin), RECON-74/75/76 and RECON-87 (stored cut). Generate texts with the real Hermes code at $HERMES_SRC where possible (as tests/property/hermes_search_gen.py and hermes_preview_gen.py do) and vary W (short, long, with IBAN-like numbers, multi-line, Unicode).` },
  { name: 'releases-oracle', focus: `FOCUS: releases and the oracle. one_click_eligible, typed per-row release enforced on the server (try every API route and body shape directly), B6 / D3 states, 'none needs every text in hand', mark_later_withhold and RECON-72's put_stone hook on every path (withhold, decisions file live and on the test copy, restore with and without the removals-only file, Settle, legacy, startup repair, seeding), trust pairing (releases_covering_stored, exempt_covers, RECON-73 sites incl. importer _readable_uids which was left unchanged), RECON-84 (release of a later-backup hold covers its compared content), RECON-90 (member rewritten in place), RECON-92 (piece of the withheld fold vs all_in_hand: try hard to build a reachable shape), the export gate. ORACLE: check that oracle changes D-52..D-65 did not weaken any property (assert counts, self-tests, run each oracle change's mutant), that the round-4 arm's simulator conforms to the pinned Hermes, and that the 1,328 failing round-4-arm runs at F-R3 are really in the known classes the triage claims (sample at least 40 across classes in progress/C1-seeds/triage-r4.txt and re-derive their class independently).` },
]

phase('Skeptics')
const results = await parallel(SKEPTICS.map(s => () =>
  agent(`${COMMON}\n\nYour name: ${s.name}.\n${s.focus}`, { label: `skeptic-${s.name}`, phase: 'Skeptics' })
    .then(r => ({ skeptic: s.name, report: r }))))
return results
