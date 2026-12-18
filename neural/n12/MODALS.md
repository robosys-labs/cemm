# Predictive and capacity modifiers in CEMM

**18 December 2026 · Native-code investigation and authored controls**

CEMM has native machinery for conditional forecasts and a historical implementation of distinct modal meanings. The active U10 and N11 paths preserve only part of that work. A time index identifies when a statement applies. The force of a statement determines whether a predicted, possible, permitted or achievable event actually occurred.

## Three paths, three different results

| Component | Behavior observed |
|---|---|
| U10 and N11 controlled English | Both represented *will* as future. Both collapsed *can*, *may*, *might*, *could* and *would* into possible. All 14 non-actual variants left the prior location intact. Six were unresolved. |
| N11 persistent book reader | Four of 14 non-actual variants overwrote the prior location. They were *will*, *can*, *shall* and *must*. |
| Earlier archived nucleus | *Will* produced a future operator. *Is able to*, *is allowed to* and *is required to* produced distinct capability, permission and obligation forms. Ambiguous *can* remained open. |

The current controlled adapter and book reader operate independently. In U10, `language.py` lines 13–15 and 126–128 select one mode and a polarity. `engine.py` lines 121–142 and 324–350 retain non-assertions without executing their effects. Reading ordinary prose via Machine.retain instead creates a source-owned reading record. A successful answer in that path does not prove that the event occurred.

In the N11 book reader, `english8.py` classifies potential or denied predicates through cues and restrictions. *Can*, *will*, *shall* and *must* have no equivalent restriction there. `decode11.extract` therefore produced a clear move with actor Ada and destination Rome for each. `decode11.effects` and `narrative11.claims` projected the move into a location change. The first divergence occurs at the adapter's event scope, before ranking and state persistence. All four false current-location answers came from the resulting state. For the explicit ability and permission paraphrases, the current location stayed Paris, yet the question about where Ada **can** move also returned Paris. Preventing a false write alone cannot answer a modal question.

Each control began with Ada in Paris and then described movement to Rome. A completed move changed the location in all three active paths. Withdrawal restored Paris and historical replay restored the earlier result in all 15 variants. Controlled reads used verified input and disabled the one-tick location expiry to isolate mode semantics. The future statement still left Paris unchanged at tick 48. This is a hold, with no automatic future execution.

## What the native components already support

**Structured forecasting.** The bundled U10 `cemm_next/nucleus16/kernel.py` exposes alternative worlds and guarded projections. `uncertainty.py` lines 88–100 and 133–163 implement simulate, reading and forecast. A direct probe supplied binary alternatives with opposite outcomes. Forecast returned OPEN before any observation. Four synthetic receipts with three successes produced a smoothed 2/3 forecast. A receipt inconsistent with the proposed transition returned CONFLICT. Withdrawal and historical replay independently restored 2/3. This tests a specified model and supplied observations. It does not show that the prose reader automatically translates *will* into that model.

**Reachability.** The bundled `cemm_next/nucleus16/plans.py` lines 43–92 searches for actions satisfying goals across compatible structured models. Executable preconditions, agent ability and normative permission are separate questions. This planner was inspected but its performance on language input was not evaluated.

**Modal meaning and learning.** A separate earlier source tree at `C:\dev\cemm\archive\nucleus` contains a richer mechanism. Its `language_en.json` lines 348–356, 1195–1246 distinguish explicit phrases and keep alternatives for ambiguous words. *Can* and *could* admit ability, permission or possibility. *May* admits permission or possibility. *Must* admits obligation or necessity. The adapter at `language.py` lines 1817–1846 preserves negation scope. In actual decoding, *Dana cannot wait* produced an outer negation of an unresolved modal. *Dana can not wait* retained an unresolved negation attachment. This matters because inability to act and ability to refrain are different claims.

The archived `grounding.py` function modal_context near line 852 searches active source evidence for the same action and participants with an explicit modal meaning. It preserves competing readings, respects source withdrawal and keeps the action itself unasserted. `world.py` near line 1027 marks unresolved readings incomplete. This context resolution was inspected in code. The probe executed the surface decoder, not the full historical learning pipeline. It also found limitations. A missing door referent yielded an unresolved fragment and *Dana shall wait* returned a bare wait node.

## Architectural implication

Retain speaker, time, condition, polarity, evidence and nested modal operators on each addressed event. Distinguish an agent's capacity, an authority's permission, possibility and predicted occurrence. Preserve unresolved senses where evidence is insufficient. Prefer a source-backed explicit paraphrase for the same participants and action over an unqualified default. A successful performance may support a capacity judgment under the observed conditions. It cannot establish permission or guarantee future success. Check prediction accuracy only against independently observed outcomes with compatible time and context.

## N12 results

The persistent reader preserved Paris for all 14 non-completed movement variants and changed the location to Rome for the actual move. It answered Rome to a matching future question and to a matching can question without changing the factual location. All withdrawal and historical replay checks passed. The controlled U10 adapter and the archived code were left intact.

N12 adds an independently implemented shared world representation. The English prose adapter maps explicit ability, permission, obligation and expected events into it. Bare can is underspecified. The book method modal_senses compares other visible records for matching action, participants and polarity. An ability witness selects ability, a competing permission witness reopens the interpretation, and withdrawal recomputes the result. This is an inspection and reasoning API. It does not silently rewrite existing events or automatically expand every answer.

The new code remains narrower than the archived composition system. It groups several uncertain modals, does not model every attachment of negation or distinguish all deontic and epistemic readings of must and may. A prediction is separate from a completed outcome. The structured forecast test measures a branch probability after explicitly supplied readings. The prose future marker alone provides no calibrated probability.

## Reproduction

Run from the investigation folder under Python with the source roots as separate arguments. The N11 directory is the original build's runtime. Each root loads in a separate process.

~~~powershell
python -B probe.py C:\dev\CEMM_U10 PATH_TO_N11_RUNTIME C:\dev\cemm\archive PATH_TO_N12_RUNTIME
~~~

U10.json, N11.json, N12.json and archive.json contain the original authored probes, results and source digests. These diagnostics are separate from the comprehension panels.
