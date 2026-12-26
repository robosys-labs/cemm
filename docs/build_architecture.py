"""Generate docs/architecture.html — self-contained architecture visualizations.

Run:  python -B docs/build_architecture.py
Regenerates the single-file HTML (inline CSS/JS/SVG, no external assets).
Diagram data below is the source of truth; keep it in sync with the code
it describes (see docs/ARCHITECTURE.md for the text version).
"""
import json
from pathlib import Path

# ---------------------------------------------------------------- nodes
# kind -> color layer: in=input, build=situation build, sub=substrate,
# qry=query path, lrn=learning, chat=conversation, eval=evaluation
NODES = {
 # --- system context ---
 "user": ("Contributor / user", "browser · library · scripts", "in",
   "Anyone driving the system: the web Reading Room, direct `Sapiens` library calls (tests, demos, panels), or CLI scripts. All paths converge on the same facade — there is no second reader.",
   "If a behavior cannot be reached through `Sapiens`, it does not exist for users."),
 "chatui": ("Reading Room UI", "chat/app.js · index.html · app.css", "chat",
   "Browser front-end: story/document switcher, source chips, answer cards with alternatives and clarify buttons, reasoning inspector. Renders exactly what the session returns; it never interprets language itself.",
   "Display fallbacks (unknown-status text) live here; factual answers always come from the session payload."),
 "http": ("Loopback HTTP server", "chat/__main__.py", "chat",
   "Standard-library HTTP server on 127.0.0.1. Serves the UI, guards POSTs with a per-session token header, one MiB body cap. Stateless: all truth lives in the checkpoint file.",
   "Token + stamp checks are concurrency guards, not semantics."),
 "session": ("Conversation session", "chat/session.py · Conversation", "chat",
   "Serializes turns against a checksummed checkpoint (journal + chat_v1 metadata, saved atomically). Actions: talk / read / ask / teach / clarify / correct / retract / new / switch. Holds no meaning of its own.",
   "A rejected turn discards only the in-memory working copy; the file is the unit of publication."),
 "facade": ("Sapiens facade", "cemm_sapiens/facade.py", "in",
   "The one public API: read / read_batch / assert_event / observe / decide / ask / choose / clarify / teach_* / correct / retract / withdraw / fork / summarize / verify / explain / save / load. Owns the journal, the language memory, the view cache, and rollback snapshots.",
   "Every commit snapshots language state first; a failure anywhere in learning passes rolls the whole turn back."),
 "journal": ("Journal", "cemm_sapiens/journal.py · Record", "sub",
   "Append-only immutable records: (rev, source, document, kind, payload, valid, branch). Kinds include text, lesson, marker, tracks, concept, structured, perception, withdraw. `active()` folds withdrawals to produce the live record list for a document/revision/branch.",
   "Records are never mutated; correction = withdraw + replacement at the original time."),
 "language": ("Language memory", "cemm_sapiens/acquired.py · AcquiredLanguageMemory", "lrn",
   "Owns everything the reader knows about forms: starter curriculum (curricula/*.json), runtime lessons, learned operator posteriors and effects, corroborated constructions, schema memory. Rebuilt atomically on every learn/retract; `fingerprint` + `_proposal_version` version every derived cache.",
   "This is the ONLY place language-specific forms live. Code never names a surface word."),
 "kernel": ("BeliefKernel (nucleus)", "cemm_sapiens/nucleus.py · BeliefKernel", "sub",
   "Durable native meaning substrate: entities, mentions, bindings, states (fluents), events/frames, quantities/inventories, collections, causes, conditionals, temporal links, schemas, interpretations, source accounts, readings. Modality-independent: epistemic mode and scope live on the rows, not in separate worlds.",
   "One kernel per Situation build. Queries never mutate it; builds write it once, deterministically, from records."),
 # --- ingestion ---
 "segment": ("Segmentation", "facade.segment · acquired.segment", "in",
   "Splits incoming text into sentences. Abbreviation stems come from curriculum data (`abbreviations`), learned segment punctuation from the lexicon edges — never a hardcoded abbreviation list in code.",
   "Segmentation mistakes become record boundaries; keep them conservative."),
 "commit": ("_commit transaction", "facade.py · Sapiens._commit", "in",
   "Validates a batch, snapshots language state (rollback copy), appends journal records, rebuilds the view, then runs learning passes. On any exception: journal and language are restored and the error re-raised — a failed turn changes nothing.",
   "Learning mutations happen only inside this transaction."),
 "activate": ("_activate (view build)", "facade.py · _activate / view()", "build",
   "Clears the view cache and builds (or reuses a cached) Situation for (document, revision, branch, source, at). Also projects claims into the legacy training World/Branches for old observers.",
   "The view cache is capped (12 entries); views are disposable, the journal is truth."),
 "learnpasses": ("Learning passes", "acquired.learning_evidence / reconcile_* / observe_episode", "lrn",
   "After each commit with fresh records: admission audit per record → reconcile operator effects → reconcile groundings (semantic-rule observations) → observe episodes (constructions). Any change flips `changed` and triggers one rebuild with the new language.",
   "Passes only learn from admitted, certified, non-scope-leaking evidence (learning_gate)."),
 # --- situation build ---
 "setup": ("Build setup", "situation.py · Situation.__init__", "build",
   "Per-build state: source accounts prepared per text record (obligations inventory), selection/transition lessons taught into the kernel, empty registries (labels, names, claims, spans, alignments).",
   "Accounts are sealed per record; later passes only read/link them."),
 "readloop": ("_read: per-record decode", "situation.py · _read", "build",
   "For each record in order: tokenize, propose readings, register glosses/alignments, then build claims proposal-by-proposal while discourse state (last claims, entities, focus) evolves. Scenario (fronted generic-time) and quote attribution carry across records within the build.",
   "Entity identity belongs to the overt mention, not to the role a parse chose — rival readings of one mention share its referent."),
 "proposals": ("Proposal generation", "acquired.statements + grounding.maximal/pieces/analyses/align/refine", "build",
   "Language-memory proposals for one record: chart frames from the Lexicon/Scene, factored into clause pieces, analyzed, aligned to source spans, refined (modality, quantity, setting). Taught constructions from Knowledge.parse take precedence when present. Results are memoized per (language version, record, text).",
   "Proposals are hypotheses with confidences and interpretations — never admissions."),
 "claimloop": ("Claim construction", "situation.py · claim loop + _entity", "build",
   "Each surviving proposal becomes a Claim: discourse_joint.bind resolves role fillers, _entity resolves pronouns/references/possessors/shades/collections with proof dependencies attached to the smallest affected port. Blocked proposals are recorded, never silently dropped.",
   "A name supplies no gender/identity evidence; pronoun binding stays unresolved rather than guessing."),
 "enrich": ("Discourse enrichment", "discourse_joint.enrich / bind", "build",
   "Joint discourse constraints over the record stream: candidate domains per port, gender/plural compatibility, topic continuity — computed against the evolving claim graph, scoped to the current context.",
   "Scoped/denied/quoted content never leaks into unconditional candidacy."),
 "glossalign": ("Gloss + alignment learning", "situation.py · _read gloss stage", "build",
   "In-prose teaching within one read: equivalence/copula+gloss-head patterns register source-owned form equivalences; cross-situational frame signatures (same frame, one differing occupant) align unknown forms to known ones after ≥2 distinct signatures. Both replay/retract with their source record.",
   "Single pairs and name/pronoun alternations teach nothing; quoted/reported glosses are inert."),
 "finish": ("_finish: global passes", "situation.py · _finish", "build",
   "Order matters: revisit → reconsider → schema reconstruct → continuity domains (only when amount claims exist) → _execute → temporal-boundary links → result/explicit/relational causes → content links → discourse.compose → accounting.attach → schema compose → continuity rebuild → open-model carry → semantic/world hashes.",
   "Execution consumes domains built from current evidence; the second continuity build refreshes them after composition writes."),
 "execute": ("_execute (actualization)", "situation.py · _execute + _write", "build",
   "Turns claims into kernel fluents: events, states (owner/custody/location/color/attribute/condition with epistemic mode from phase/tense/scope), quantities/inventories, recipients, names, effects from lessons and learned schemas. Disputed keys and unsettled claims are blocked, not asserted.",
   "Scoped, denied, modal or hypothetical content keeps its envelope on every fluent it writes."),
 # --- substrate ---
 "claim": ("Claim", "situation.py · Claim dataclass", "sub",
   "One proposed occurrence: uid, op, roles (port→entity), sign, phase, context (scope), proof (Evidence leaves), interpretation id, missing roles, tense/aspect. Claims are the currency between decoding and execution.",
   "Sign/phase/context are part of identity for disputes — the same key with opposite sign is a conflict, not an overwrite."),
 "evidence": ("Evidence", "nucleus.py · Evidence", "sub",
   "Provenance leaves: (source, channel, detail). Channels include report/perception (journal anchors), lesson, semantic_rule/support, induced_effect, schema_projection, relational_abduction. Proofs are tuples of leaves; validate() re-checks every leaf against live records.",
   "A guess never proves itself: learned hypotheses carry their teaching sources as dependencies."),
 "queryplan": ("QueryPlan", "nucleus.py · QueryPlan", "sub",
   "Executable question form: select variable(s), constraint terms (event/role/state/quantity/path/content/frame/compute…), aggregation. Plans are data — the same algebra the kernel solves for statements is used to answer questions.",
   "Plans are built by compilers, audited by proof.covers_question, and executed by logic.solve."),
 "stores": ("Kernel stores", "nucleus.py · BeliefKernel fields", "sub",
   "entities/mentions/bindings · states · events/frames · quantities/inventories · collections · causes/conditionals/temporal · schemas/relation_schemas · interpretations · accounts/readings · paths/ordinals/goals.",
   "Identity is provisional: mentions and collections keep alternatives addressable instead of forcing a winner."),
 "epistemic": ("Epistemic modes", "nucleus.py · Epistemic", "sub",
   "Every fluent/event carries a mode derived from claim phase/tense/scope: OBSERVED, REPORTED, PREDICTED, COUNTERFACTUAL, UNRESOLVED, DENIED… Modes gate admission and projection; they never rewrite the underlying claim.",
   "Preferred hypotheses may compute; only verified proofs admit as facts."),
 # --- query pipeline ---
 "decide": ("decide()", "facade.decide → decision.answer", "qry",
   "Entry for every question. First the retelling route (order/narrative requests), then native answer(); supported/contradicted/assumed/disputed decisions must survive replay verification or they are demoted to unresolved.",
   "A native answer is never returned on the compiler's say-so alone."),
 "compile": ("Compiler.compile", "questions.py · Compiler", "qry",
   "Stages, all kept live simultaneously: semantic_query.compile_graph → taught Knowledge constructions → semantics.inverse→plans → coordinated subjects → _acquired (the big proposal loop: owner/color/kind/name/attribute states, number stock+event amounts, person/object/location/time/manner slots, matrix reheading, spatial joins). Universal-quantifier and initial-anchor rewrites wrap the results.",
   "Compilation must not switch an interpretation family off because a richer one exists; completeness is judged later."),
 "draft": ("Draft (deferred obligations)", "draft.py · Draft(Compiler)", "qry",
   "When compilation leaves unknowns, Draft keeps missing anchors as explicit ?ref obligations with candidate domains instead of inventing entities. Deferred plans execute only when no native plan exists.",
   "Absence of candidates means empty domain — never an anonymous hole filled by guessing."),
 "executeq": ("Execution + audit", "decision.execute · logic.solve · proof.covers_question", "qry",
   "Plans are solved against the kernel (including polar negation witnesses). Material coverage is audited independently of truth: executable rivals that cover the question establish the required topology for a complete candidate.",
   "Incomplete coverage keeps candidates live at measured probability; it does not manufacture certainty."),
 "interpret": ("Interpretation → Decision", "open_model.interpret · Decision", "qry",
   "Merges execution witnesses, coverage and surface completion into one distribution and a Decision: status (supported/contradicted/assumed/disputed/hypothesis/unresolved/unknown/incomplete/tentative), value, alternatives, evidence, proofs, spans, reasoning trace.",
   "Hypotheses are reported as hypotheses. Unresolved keeps alternatives visible for clarification."),
 "verify": ("Proof verification + replay", "proof.validate / covers_question · facade._replays", "qry",
   "Structural witness check independent of parsing: hash integrity, leaf-by-leaf evidence against live claims/accounts, alignment reconstruction; then covers_question material audit; then subset replay — rebuild from only the evidence sources and require the same answer.",
   "If replay disagrees, the answer is demoted to unresolved. This is the anti-hallucination gate."),
 # --- learning ---
 "lessons": ("Lessons (teaching API)", "facade.teach_* · lesson()", "lrn",
   "Source-owned, retractable teaching: operator forms, pronoun bindings, role selections, guarded transitions, effects, associations, confirmations of pending forms, local reference resolutions. Every lesson is a journal record and replays/retracts with its source.",
   "Lessons are evidence with provenance, never silent code changes."),
 "rebuild": ("Language rebuild", "acquired._rebuild", "lrn",
   "Merges base curriculum + lessons into one canonical data mapping, rebuilds Scene/Lexicon (forms, tags, paradigms, Morph), operator posteriors (cross-situational effect alignment) and corroborated constructions, then fingerprints the result and bumps the proposal version.",
   "Derived charts compile only from certified, independent demonstrations."),
 "statements": ("statements() proposals", "acquired.statements · grounding.maximal", "lrn",
   "Turns one record's tokens into ranked FormProposals using the current lexicon, constructions, operator meanings (lemma + probable_operator_meanings distribution over reversible roots) and schema projections.",
   "Morphology proposes roots; it never decides identity by spelling alone."),
 "posteriors": ("Operator posteriors & effects", "acquired._rebuild_operator_posteriors · effects()", "lrn",
   "Aligns unfamiliar operators with known ones from shared effect patterns across independent bindings (≥2 distinct bindings required). Learned effects are applied during _execute as conditional consequences with their support sources attached.",
   "A learned hypothesis never authenticates its own premises."),
 # --- chat ---
 "chatflow": ("Chat turn flow", "chat/session.py · _apply/respond", "chat",
   "talk splits prose from a final question; read ingests prose; ask never writes; teach saves a global verb lesson; clarify applies a local reference lesson for the exact unresolved mention; correct replaces one sentence at its original time; retract withdraws a source (corrections restore predecessors). Every response also carries a knowledge_snapshot — entities, current states, events, quantities and open items — rendered live in the Knowledge panel (changed cards flash; a 4s poll picks up other windows).",
   "One question per turn is enforced; stale stamps conflict instead of overwriting. The snapshot is read-only presentation of the built view."),
 "skill": ("Social skill layer", "chat/session.py · _social_kind/_social_text (curriculum chat_skill)", "chat",
   "Greetings, thanks, farewells, identity and wellbeing turns answered from curriculum-declared vocabulary and response strings — only when the native reader abstains, always labeled as skill behavior, never as evidence and never overriding a native answer.",
   "Skill text is presentation data in the curriculum, not meaning: it carries no proof and writes no story record."),
 # --- evaluation ---
 "gates": ("Test gates", "checks/ · tests/ · acceptance/", "eval",
   "`python -B -m unittest discover -s checks|tests|acceptance` with PYTHONHASHSEED=42. checks = mechanism controls, tests = integration + legacy training stack, acceptance = release gates. Docs/code changes must keep all green; failures are reported, never hidden by raising limits.",
   "Run the gate that matches your change's blast radius; run all three before committing."),
 "panels": ("Panels & fresh benchmark", "evaluation/*.txt · run_panel_generic · compare_neutral", "eval",
   "Frozen panels: sealed/blind story panels, neutral (a9) sets, Gutenberg fables; plus fresh post-freeze prose authored for promotion decisions. Grade committed answers only; wrong and miss are reported separately — abstention is never scored as comprehension.",
   "Never tune to a panel item: fix mechanisms, then re-measure everything."),
 "seal": ("Release seal", "CONTENTS.sha256 · a22_langgen_source.seal.json", "eval",
   "Per-file SHA-256 manifest (200 entries) plus an aggregate over cemm_sapiens sources: sha256 of the sorted {file: hash} JSON. Regenerate after any code change (make_seal.py in the session tooling); the gate + panels must be re-run before resealing.",
   "If CONTENTS disagrees with the tree, the tree is not the sealed release."),
}

# ---------------------------------------------------------------- diagrams
# rows are top-to-bottom stages; each row is left-to-right parallel boxes.
DIAGRAMS = [
 dict(id="system", title="1 · System context — who talks to what",
   blurb="Every entry point (web UI, library calls, tests, panels) converges on the same `Sapiens` facade. There is exactly one reader; the web layer is an adapter, never a second reasoner.",
   rows=[["user"], ["chatui", "facade"],
         ["http"], ["session"], ["facade", "journal", "language"], ["kernel"]],
   links=[("user","chatui"),("user","facade"),("chatui","http"),("http","session"),
          ("session","facade"),("facade","journal"),("facade","kernel"),("journal","kernel"),("language","kernel")],
   wide=True),
 dict(id="ingest", title="2 · Ingestion pipeline — text to journal to view",
   blurb="Writing is transactional: validate → snapshot language → append immutable records → rebuild the view → learn from the fresh records → rebuild again only if learning changed the language. Any failure rolls the whole turn back.",
   rows=[["user"], ["segment"], ["commit"], ["journal"], ["activate"], ["learnpasses"]],
   links=[("user","segment"),("segment","commit"),("commit","journal"),("journal","activate"),
          ("activate","kernel"),("activate","learnpasses"),("learnpasses","language"),("language","activate")]),
 dict(id="build", title="3 · Situation build — records to meaning",
   blurb="A Situation is a deterministic rebuild from records. `_read` decodes records sequentially while discourse state evolves; `_finish` then runs global passes (execution writes fluents into the kernel). Nothing is admitted incrementally — the journal is the truth and every build replays it.",
   rows=[["journal"], ["setup"], ["readloop"], ["proposals"], ["enrich"], ["glossalign"], ["claimloop"], ["finish"], ["execute"], ["kernel"]],
   links=[("journal","setup"),("setup","readloop"),("readloop","proposals"),("proposals","enrich"),
          ("enrich","claimloop"),("claimloop","glossalign"),("glossalign","finish"),("finish","execute"),("execute","kernel")]),
 dict(id="substrate", title="4 · Native meaning substrate",
   blurb="One typed algebra for statements and questions alike. Claims carry proof and scope; fluents carry epistemic mode and time intervals; competing interpretations stay addressable instead of being collapsed.",
   rows=[["claim", "evidence", "queryplan"], ["stores"], ["epistemic"]],
   links=[("claim","stores"),("evidence","stores"),("queryplan","stores"),("stores","epistemic")],
   wide=True),
 dict(id="query", title="5 · Query pipeline — question to verified answer",
   blurb="All interpretation families stay live through compilation; completeness (material coverage) and execution decide what may carry a proof. The final gate is replay: rebuild from only the evidence sources and require the same answer.",
   rows=[["user"], ["decide"], ["compile"], ["draft"], ["executeq"], ["interpret"], ["verify"]],
   links=[("user","decide"),("decide","compile"),("compile","executeq"),("compile","draft"),
          ("draft","executeq"),("executeq","interpret"),("interpret","verify"),("verify","kernel")]),
 dict(id="learning", title="6 · Learning loop — lessons, observations, rebuilds",
   blurb="Everything the reader knows about forms is data: starter curriculum, runtime lessons, and observations admitted from its own reading. Rebuilds are atomic and versioned (`fingerprint`, `_proposal_version`); derived charts compile only from certified independent demonstrations.",
   rows=[["lessons", "user"], ["rebuild"], ["statements", "posteriors"], ["kernel"]],
   links=[("lessons","rebuild"),("statements","rebuild"),("rebuild","posteriors"),("posteriors","kernel"),("statements","kernel")],
   wide=True),
 dict(id="chat", title="7 · Conversation flow (Reading Room)",
   blurb="The web client records actions; all assertions and answers belong to Sapiens. Social turns are a labeled skill layer over the same decide() path — they never write story evidence and never override a native answer.",
   rows=[["user"], ["chatui"], ["http"], ["session"], ["chatflow"], ["skill", "decide"]],
   links=[("user","chatui"),("chatui","http"),("http","session"),("session","chatflow"),
          ("chatflow","decide"),("chatflow","skill"),("skill","decide")]),
 dict(id="eval", title="8 · Evaluation gates and release seal",
   blurb="Three unittest suites guard mechanisms, integration and acceptance. Frozen panels measure comprehension without tuning to items; wrong answers and abstentions are reported separately. The seal binds the exact released sources.",
   rows=[["gates"], ["panels"], ["seal"]],
   links=[("gates","panels"),("panels","seal")]),
]

# ---------------------------------------------------------------- rendering
W, NW, NH, ROWP, PAD = 980, 216, 62, 158, 18
KIND_COLOR = {"in": "#2563eb", "build": "#7c3aed", "sub": "#b45309",
              "qry": "#15803d", "lrn": "#be185d", "chat": "#0f766e", "eval": "#475569"}

def wrap(text, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > width:
            lines.append(cur); cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur: lines.append(cur)
    return lines

def diagram_svg(d):
    rows = d["rows"]
    pos = {}
    height = PAD * 2 + (len(rows) - 1) * ROWP + NH
    for r, row in enumerate(rows):
        total = len(row) * NW + (len(row) - 1) * 24
        x0 = (W - total) / 2
        for c, nid in enumerate(row):
            pos[nid] = (x0 + c * (NW + 24), PAD + r * ROWP)
    marker = f"arr-{d['id']}"
    out = [f'<svg viewBox="0 0 {W} {height}" role="img" aria-label="{d["title"]}" '
           f'style="width:100%;height:auto;display:block">',
           f'<defs><marker id="{marker}" viewBox="0 0 10 10" refX="9" refY="5" '
           'markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
           '<path d="M0,0 L10,5 L0,10 z" fill="#64748b"/></marker></defs>']
    # edges first (under boxes)
    seen = set()
    for a, b in d["links"]:
        if (a, b) in seen or a not in pos or b not in pos: continue
        seen.add((a, b))
        ax, ay = pos[a][0] + NW / 2, pos[a][1] + NH
        bx, by = pos[b][0] + NW / 2, pos[b][1]
        midy = (pos[a][1] + NH + pos[b][1]) / 2
        if pos[b][1] > pos[a][1]:
            path = f"M{ax},{ay} V{midy} H{bx} V{by-3}"
        else:  # feedback: route around the right edge
            rx = W - 8
            path = f"M{pos[a][0]+NW},{pos[a][1]+NH/2} H{rx} V{pos[b][1]+NH/2} H{pos[b][0]+NW+3}"
        out.append(f'<path d="{path}" fill="none" stroke="#64748b" stroke-width="1.6" marker-end="url(#{marker})"/>')
    for nid, (x, y) in pos.items():
        title, sub, kind, desc, watch = NODES[nid]
        color = KIND_COLOR[kind]
        out.append(f'<g class="node" data-node="{nid}" tabindex="0" role="button" '
                   f'aria-label="{title}" style="cursor:pointer">'
                   f'<rect x="{x}" y="{y}" width="{NW}" height="{NH}" rx="10" '
                   f'fill="white" stroke="{color}" stroke-width="2"/>'
                   f'<rect x="{x}" y="{y}" width="{NW}" height="7" rx="3" fill="{color}"/>')
        for i, line in enumerate(wrap(title, 26)[:2]):
            out.append(f'<text x="{x+NW/2}" y="{y+24+i*14}" text-anchor="middle" '
                       f'font-size="13.5" font-weight="700" fill="#0f172a">{line}</text>')
        out.append(f'<text x="{x+NW/2}" y="{y+NH-8}" text-anchor="middle" '
                   f'font-size="10.5" fill="#64748b">{sub}</text></g>')
    out.append("</svg>")
    return "\n".join(out)

CSS = """
body{font-family:system-ui,-apple-system,'Segoe UI',sans-serif;margin:0;background:#f1f5f9;color:#0f172a}
header{background:#0f172a;color:#e2e8f0;padding:28px 24px}
header h1{margin:0 0 6px;font-size:26px} header p{margin:0;color:#94a3b8;max-width:900px}
nav{background:#1e293b;padding:8px 24px;position:sticky;top:0;z-index:5}
nav a{color:#cbd5e1;margin-right:14px;text-decoration:none;font-size:13.5px}
nav a:hover{color:white}
main{max-width:1240px;margin:0 auto;padding:18px 20px 60px}
section{background:white;border-radius:14px;padding:20px 22px;margin:18px 0;box-shadow:0 1px 4px rgba(15,23,42,.12)}
section h2{margin:2px 0 8px;font-size:20px}
section p{max-width:980px;line-height:1.55;color:#334155}
#detail{position:sticky;top:52px;float:right;width:330px;margin:18px 0 18px 18px;background:#0f172a;color:#e2e8f0;
 border-radius:14px;padding:18px 20px;box-shadow:0 2px 10px rgba(15,23,42,.35)}
#detail h3{margin:4px 0 6px;font-size:17px;color:white}
#detail .files{font-family:ui-monospace,monospace;font-size:12px;color:#7dd3fc;margin-bottom:8px}
#detail p{font-size:13.5px;line-height:1.55;color:#cbd5e1}
#detail .watch{border-top:1px solid #334155;padding-top:8px;color:#fbbf24;font-size:13px;line-height:1.5}
#detail .hint{color:#94a3b8;font-size:12.5px}
.node:focus{outline:none} .node:focus rect{stroke-width:3.5}
.node.sel rect{fill:#eff6ff}
table{border-collapse:collapse;width:100%;font-size:13.5px}
th,td{border:1px solid #e2e8f0;padding:7px 10px;text-align:left;vertical-align:top}
th{background:#f8fafc} code{font-family:ui-monospace,monospace;background:#f1f5f9;padding:1px 5px;border-radius:5px;font-size:12.5px}
.callout{background:#fffbeb;border:1px solid #f59e0b;border-radius:10px;padding:12px 16px;margin:14px 0;line-height:1.55}
@media(max-width:900px){#detail{float:none;width:auto;position:static}}
"""

JS = """
const NODES = %s;
const panel = document.getElementById('detail-body');
function show(id){
  const n = NODES[id]; if(!n) return;
  document.querySelectorAll('.node.sel').forEach(e=>e.classList.remove('sel'));
  document.querySelectorAll('.node[data-node="'+id+'"]').forEach(e=>e.classList.add('sel'));
  panel.innerHTML = '<h3></h3><div class="files"></div><p></p><div class="watch"></div>';
  panel.querySelector('h3').textContent = n[0];
  panel.querySelector('.files').textContent = n[1];
  panel.querySelector('p').textContent = n[3];
  panel.querySelector('.watch').textContent = 'Watch: ' + n[4];
}
document.querySelectorAll('.node').forEach(el=>{
  el.addEventListener('click',()=>show(el.dataset.node));
  el.addEventListener('keydown',e=>{ if(e.key==='Enter'||e.key===' '){e.preventDefault();show(el.dataset.node);} });
});
"""

COOKBOOK = [
 ("Add support for a new language", "Ship data, not code: a curriculum (inventory tags/forms, roles, paradigms, compositions, orthography) plus runtime lessons for anything taught live. Verify with a custom-language control (a lesson declaring cues in invented forms) before touching code — the gate `checks/test_gloss_learning.py` and native-be tests show the pattern (`cues:{cop:[...]}`)."),
 ("Teach a new verb meaning in prose", "Write the gloss in running text (`X means Y`, `X means to Y`, `X is a word for Y`) or use `teach_operator`. Glosses register only for unknown single forms, never for quoted/reported vocabulary, and retract with their source."),
 ("Debug a wrong answer", "First `explain()` (trace: observations, effects, blocked transitions), then check `verify()` replay. Inspect claims + kernel states for the record, `blocked` entries, and the compiled plan (`Compiler.compile` + `unknown` set). A supported answer that fails subset replay is demoted automatically — reproduce that path before changing scoring."),
 ("Debug an abstention (unknown)", "Check in order: (1) statement claims for the record (garbled/missing roles?), (2) compiled requests and `compiler.unknown`, (3) entity resolution for the question's surfaces, (4) execution truncation (competing partials). Fix the earliest stage that diverges; never widen execution to accept a plan whose constraints the claims do not satisfy."),
 ("Add a semantic cue (new distinction)", "Declare it in data through a supported mechanism — inventory tag taught by lessons, a construction, a semantic rule/composition, a converse, a paradigm slot — and consume it by tag/role/relation in code. If no existing mechanism can express it, extend the mechanism with a custom-language teachability test. Never add a code-side word list or a check keyed on a surface form (AGENTS.md invariant)."),
 ("Add a conversational skill response", "Declare the cue forms and response strings in curriculum data (`chat_skill`), classify by tags in `chat/session.py`, and only fill turns the native reader left unanswered. Skill text is labeled, carries no evidence, and writes no story record."),
 ("Change execution semantics", "Effects live in `_execute`/`_write` (situation.py) and kernel stores. Respect scope envelopes (context/sign/phase) on every fluent you write; add a check with a scoped/denied counterexample."),
 ("Run the gates", "`$env:PYTHONHASHSEED=42; python -B -m unittest discover -s checks|tests|acceptance`. Panels: sealed/blind story panels, neutral sets, fables (see evaluation/). Report wrong and miss separately — never hide an abstention as a pass or a regression as noise."),
]

def main():
    nav = "".join(f'<a href="#{d["id"]}">{d["title"].split("·")[0].strip()}</a>' for d in DIAGRAMS)
    parts = []
    for d in DIAGRAMS:
        parts.append(f'<section id="{d["id"]}"><h2>{d["title"]}</h2><p>{d["blurb"]}</p>{diagram_svg(d)}</section>')
    cook = "".join(f"<tr><td><b>{a}</b></td><td>{b}</td></tr>" for a, b in COOKBOOK)
    html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CEMM Sapiens — Architecture &amp; Contributor Visual Guide</title><style>{CSS}</style></head>
<body>
<header><h1>CEMM Sapiens — Architecture Visual Guide</h1>
<p>How input becomes meaning and meaning becomes verified answers. Click any box in any diagram
for its responsibilities, key files, and invariants. Text version: <code>docs/ARCHITECTURE.md</code>.
Regenerate with <code>python -B docs/build_architecture.py</code>.</p></header>
<nav>{nav}<a href="#cookbook">Cookbook</a></nav>
<main>
<aside id="detail"><div id="detail-body"><h3>Select a component</h3>
<p class="hint">Click any box in the diagrams. Same component may appear in several flows.</p></div></aside>
<div class="callout"><b>Architectural invariants (see AGENTS.md):</b> understanding is continuous and
defeasible — partial meanings compute without whole-sentence certification; strict proof gates only
verified answers, effects and admission. All code speaks the native meaning substrate (roles,
relations, tags, constructions); surface forms live only in language data. Never hardcode a
language's words into mechanisms.</div>
{''.join(parts)}
<section id="cookbook"><h2>Contributor cookbook</h2>
<table><tr><th style="width:24%">Task</th><th>How</th></tr>{cook}</table></section>
</main>
<script>{JS % json.dumps(NODES)}</script>
</body></html>"""
    out = Path(__file__).resolve().parent / "architecture.html"
    out.write_text(html, encoding="utf8")
    print("wrote", out, len(html), "bytes")

if __name__ == "__main__":
    main()
