# CEMM Nucleus 1.3

A local experiment in learning how a person describes an event, then learning from what happened. Read CEMM_Nucleus_1.3_Research.md for evidence, regressions and limits.

## Run

Extract the archive. Use Python 3.12 with assertions enabled, including the standard sqlite3 module. From this directory run

    python -B demo13.py
    python -B chat.py

Open [the studio](http://127.0.0.1:8765). Stop the local server with Ctrl+C. An optional integer argument changes the port. No model downloads or API keys are required.

In **Conversation**, select **Try a new phrase**, then **Test a second condition**, then **Withdraw and ask again**. The three steps use the same engine as the text box. Open the evidence on an answer to check the original turns. The terminal demo runs the same 21 turns.

To start fresh, clear the lesson and enter these four messages in order.

1. “Ada: No joy trying to print the guest list.”
2. “Ada: I meant I tried to print the guest list but it failed.”
3. “Ben: No joy trying to open the branch ledger.”
4. “Ada: Withdraw 2”

The third turn is a new report about opening a ledger. Withdrawing Ada’s explanation removes its license to count as an observed failure. Ordinary unprefixed messages use a single default speaker. A name prefix separates that speaker’s items, pronouns, open attempts and sources from other speakers. Everyone in one journal shares confirmed sentence patterns. The labels are for local simulation and provide no authentication or access control.

For a delayed clarification, use “Ada: By turn 1 I meant I tried to print the guest list but it failed.” To correct a particular completed attempt, use its number and identify the same item and action. A direct correction to the teaching example can suspend earlier uses. They retain their original recorded readings. A correction supersedes the earlier value. Withdrawing a correction can leave that slot open.

For the earlier lesson, select **Run first example**, then **Add a counterexample**, then **Resolve the tie**. The inputs are examples of user turns. Answers, follow-up questions and evidence come from the running learner. You can also send the suggested turns individually. After turn 19 try “Withdraw 18” and ask “Can I upload the plain memo?” again. The two explanations become distinguishable only if someone supplies the missing evidence.

For your own lesson try one statement at a time.

1. “I tried to sync the team folder.”
2. “All good.”
3. “Yes.” This confirms the meaning of “All good” for replies about outcomes.
4. “It was shared.”
5. “I tried to sync the client folder.”
6. “It failed.”
7. “No.” This answers the follow-up about whether it was shared.
8. “The sales folder is shared.”
9. “Can I sync it?”
10. “Why?”

Use “Actually, the client folder was shared” to correct a fact. Use “Attempt 1 worked” to identify an earlier attempt. Send “Post means upload” to teach an alternative action word. The reader supports a subset of English. Prefer “I tried to” plus one action word when the past tense is irregular. Keep statements about a single item. The speaker is the teacher in this local, single-user implementation.

**Experiment** retains the directory simulator. **Notebook** retains the original controlled teaching and attempt examples. Each tab uses its own browser journal. The conversation tab uses a separate 1.3 storage key. It leaves older dialogue journals untouched. The Python server replays the supplied turns and keeps no server-side conversation state. These journals are local, editable and unencrypted. Use simulated examples. Clear the lesson before starting an unrelated dialogue. The local conversation view accepts 80 turns of up to 180 characters.

## Use the new interfaces

    from language import Session, dialogue
    session = Session()
    print(session.turn("I tried to upload the agenda."))
    print(session.turn("It worked."))
    saved = list(session.records)
    assert dialogue(saved) == session.replies

To continue an old lesson, create a new Session and call turn on each saved line in order, including corrections and withdrawals. Save the reader version alongside the transcript. A forecast may be conditional on an incomplete vocabulary. Inspect answer, conditions, sources, issues and question. Readings from one session are never imported into another automatically.

The optional observation policy in distinctions.py uses the same learner. A Frame holds a local identifier and a tuple of witness dictionaries. A value of False means observed false. Omit a key if its value is unknown.

    from distinctions import Discovery, Frame, investigate, review_conclusions
    from cemm import Reading
    first = Discovery("trial", "plain")
    first.observe(Frame("base", ({"a": False, "b": False},)),
                  Reading((True,), "observer"))

See demo.py for a complete run with an independent sensor. The investigate function consumes a seed, goals, allowed original examples, an observation callback and a budget. It returns a new journal and a trace. Its default first seeks small informative changes. It can then propose distributing facts over two witnesses. The caller must enforce permitted experiments on every sensor call. Use review_conclusions when a broader check is warranted. It replays the actual history with group sizes up to all available axes, capped at five. It can reopen a previously settled answer. Persist the raw journal and policy configuration, including the level and grow setting.

The modes contrast and grow on Learner use both polarities for a measured Boolean. Both preserve unknown inputs. The second widens the conjunction only if the current width fails. Search is bounded by the proposal limit. A false reading on an initially false cell is evidence of no observed change. By itself it cannot establish an action's effect. The dialogue policy requests a contrast before offering a transferable forecast.

## Compare your own conversations

Prepare a list of pairs, each containing an expected Boolean answer and the ordered text turns of a fresh conversation. End every conversation with a forecast question. Reserve the answers for scoring. The function calls the reader with just one turn at a time.

    from experiment13 import tasks
    panel = [(True, ["I tried to file the slip and it worked.", "It was ready.",
                     "I tried to file the log but it failed.", "It was not ready.",
                     "The note is ready.", "Can I file it?"])]
    for mode in ("seed", "off", "literal", "transfer"):
        print(mode, tasks(panel, mode)["summary"])

The seed comparison routes named speakers to separate instances of the earlier reader. The off and literal controls retain direct factual restatements. Only transfer reuses the changed arguments of a sentence pattern. These tests isolate Boolean forecasts. Use the full transcript to inspect any assertion before the final question.

## Embed the learner

Copy the cemm directory into a project. For a standalone native install using only Nucleus, Answer, ask and the logical types, omit cemm/learning.py and import the desired names explicitly. The optional Learner, Scene, Reading and Prediction interfaces require that file. No experimental script is imported by the package. A Scene supplies named participants, starting state cells and the cells the sensor can report. Strings denote entities in that scene. Booleans denote flags. The high-level learner uses one action shape per journal. The lower-level Nucleus supports several forms and native operations.

    from cemm import Learner, Scene, Reading

    first = Scene("tap", {"object": "valve"},
                  [("power", "valve", True), ("seal", "valve", False)],
                  [("seal", "valve")])
    learner = Learner()
    learner.observe(first, Reading((True,), "teacher"))

    other = Scene("tap", {"object": "pump"},
                  [("power", "pump", False), ("seal", "pump", False)],
                  [("seal", "pump")])
    print(learner.ask(other))

A single demonstration leaves competing rules. See start.py for the executable experiment, persistence and retraction.

| Call | Purpose |
|---|---|
| introduce(form) on Nucleus | Register the supplied complete input shape with private, unnamed roles. The frame alone supplies no effect. |
| teach(form, meaning, ...) on Nucleus | Ground an action or a second wording in an explicit meaning. |
| observe(scene, Reading(...)) | Record an actual demonstration and return its journal number. |
| ask(scene, asof=...) | Return one forecast per sensor, statuses, model count, source numbers, model family and issues. A missing answer is None. |
| inspect(entry, fields, source) | Add a new Boolean measurement to an earlier trial. Each field is a triple of name, participant and Boolean. |
| withdraw(entry, source) | Retract one live receipt and keep the earlier history intact. |
| choose(offers, goal) | Score named, already permitted cases without consulting the sensor. |
| run(offers, sensor, budget, goal=...) | Choose offers without replacement, record the prediction before calling sensor(key, scene), then observe its Reading. With audit enabled, also try a contrasting case after agreement. |
| design(base, allowed, goal, edits=2) | Propose an experiment over the permitted substitutions. This call never invokes a sensor. |
| explore(base, allowed, goal, sensor, budget) | Iterate a generator that selects trials, calls sensor(scene), learns and stops when the goal settles or the allowance ends. Consume it in a loop as in start.py. |

The caller supplies the allowed substitutions, a maximum number of observations and an independent, permission-checked sensor. Keep the sensor in a sandbox or on an approved read-only source. A Reading is a type boundary. The host is responsible for source authentication and trustworthy observations.

For persistence serialize learner.events as JSON and restore with Learner(events, expand=..., limit=...) using the same configuration. Store the configuration alongside the journal. Temporal replay uses journal positions. The app rebuilds a fresh nucleus on demand. No arena IDs should be reused between sessions.

## Model assumptions

The learner assumes a complete input shape, a stable mapping for one action, functional before and after observations, and at most one changed address per property and arity in an isolated trial. The new instrumented mode can retain an exact observed address if its learned guard is false. Unobserved fields do not become facts. A program that lacks the correct dependency can still be wrong.

- The default uses conjunctions of at most two positive or negative equality conditions. Failure to fit a guard can trigger bounded Boolean count expansion. Use expand=False to retain the narrow model and expose unmet conditions.
- Use expand="ordered" only when increasing differences from the demonstrated successful configuration cannot restore a failed outcome. It enumerates monotone Boolean functions over at most four flags. The expanded count model allows six flags. The generic path limit is two relationships. These are finite searches.
- The general default limit is 4,096. Query overflow returns a limit status. Experiment design or training may raise OverflowError before an external observation. A prediction with status supported is conditional on the supplied evidence, rules and assumptions. It is never a permission to perform a real action.
- The learner chooses among current alternatives. It cannot infer that an unobserved variable exists solely from consistent examples. A mismatch can also reflect noise, changed behavior or an incorrect association of records. The application chooses which new sensor or representation is available.
- The UI operates on controlled examples. The full English reader, the alternate count experiments from R20 and the v1 selection benchmarks are distinct from a general conversational product. The current extended count logic is available directly through Nucleus(challenge=True). The package accepts unlabelled trials with a registered schema. It does not segment ordinary text into events on its own.

## Verification

    python -B replay.py
    python -B replay.py --full

The quick run also tests the native package with the optional learner physically removed. It reproduces both prior native comparisons, the controlled language tests and the 21-turn demonstration. The quick run checks the manifest when present, compares archived and current behavior, exercises the interfaces and reproduces all conversation panels. If Node is installed it runs a JavaScript syntax check and sends simulated control interactions through the actual HTTP service. The full run also regenerates all eight 1.1 experiments, the database studies and the 1,024 shared-state checks. It uses temporary working directories and can take several minutes. Running an individual research script directly may overwrite its corresponding evidence file.

| Evidence | Where to look |
|---|---|
| Sentence learning and use | forms.py, language.py, demo13.py, chat.py and chat.html |
| Frozen scenarios, comparison and full transcripts | trials13.py, experiment13.py and language_results/experiment.json |
| Native review of the three implementations | verify13.py, verification/ and language_results/native_*.json |
| Shared-state oracle | verification/shared_panel.py and language_results/shared_1.3.json |
| Reproducible input branches | baseline_12.zip and corrected_v11.zip |
| Source baseline and the earlier branch | baseline_11.zip, baseline_v1.zip, results/ |
| Native conflict, observation order and no-change audit | audit.py, evidence/audit_v11.json, evidence/audit_v12.json |
| Fixed observations and 12 mixed settings | bench.py, evidence/sqlite.json |
| Initial selection, planning, smallest changes first | budget.py, compare_goals.py, staged.py and corresponding evidence |
| Additional mechanisms and broader retrospective review | transfer.py, review.py and their evidence files |
| Dialogue, growth, phrasing and confirmed responses | language_eval.py, higher.py, phrasing.py, replies.py and corresponding evidence |
| Web and conversation behavior | checks12.py, checks13.py, web_actions.js |
| Implementation changes only | CEMM_Nucleus_1.3.patch |

The code patch applies to a clean extraction of the 1.2 directory with git apply. It contains source and web changes. New results, archived baselines and documentation are distributed in the full bundle. The included code is already patched. No production files or remote services are needed.
