# CEMM Neural N12 design

The baseline is the verified N12 release in `neural/n12/runtime`. All module paths below are relative to it. The root launcher starts a separate interpreter for each command. This keeps the release's top-level imports independent of historical implementations.

## Processing a question

~~~mermaid
sequenceDiagram
    participant A as English adapter
    participant R as Reader
    participant M as Meaning substrate
    participant N as Neural reader
    A->>R: Source records and question
    R->>M: Replay visible sources and inspect event roles
    M-->>R: Signed evidence, unresolved roles, alternatives
    R->>N: Propose spans or rank choices where applicable
    N-->>R: Candidate and supporting offsets
    R->>M: Compare context, extent, roles and evidence
    alt grounded or tentative reading
      M-->>R: Selected binding and source sites
    else missing or conflicting evidence
      M-->>R: Clarification or unknown
    end
    R-->>A: Reply status and evidence
~~~

The sequence illustrates dependencies. Early evidence decisions can finish before neural ranking. Stored text and current-world truth remain distinct. The adapter translates language-specific cues. A role, a shared name or a high score is insufficient to establish an event.

| Responsibility | Modules | Contract |
|---|---|---|
| Source and revision | engine.py, grounded5.py | Preserve record identity, visibility and withdrawal |
| Language | lex11.py, context12.py, decode11.py | Decode literal identity, span, argument, speaker and mode |
| Representation | semantic_math/frames11.py, semantic_math/worlds12.py | Match fixed roles within a compatible occurrence |
| Proposal and comparison | neuro_infer.py, integration10.py, preference12.py | Compare live alternatives before binding |
| Delivery | bilateral.py, neural_cli.py | Keep ordinary reply and forced assessment rank separate |
| Book history | narrative12.py, semantic_math/archive12.py | Index persistent contexts, alias evidence, relationships and dates |
| Learning | semantic_math/autonomy12.py | Reconstruct supported predictive patterns from visible observations |

## Persistent learning and revision

~~~mermaid
flowchart LR
    D[Chapter] --> C[Context and argument decoding]
    C --> W{Factual and admissible?}
    W -->|Yes| H[Observed state history]
    W -->|No| O[Scoped occurrence only]
    C --> E[Event index]
    H --> L[Independent later observation]
    E --> L
    L --> P[Provisional rule]
    E --> R[Later participant roles]
    R --> F[Adaptive role forecast]
    P --> Q[Predicted answer]
    F --> Q
    X[Withdrawal] --> V[Visibility cut]
    V --> H
    V --> E
~~~

Example with Ada in Paris and an anticipated move to Rome. The current location remains Paris. The destination of the anticipated event is Rome. Withdrawing the second source removes the future event from the current view. Its earlier revision can still be queried.

The softmax correction learns later roles. A separate learner connects observed action roles with later explicit states. Neither process updates the frozen neural encoder. Rule predictions remain tentative. A book query can fall back to retrieved excerpts, which can contain gaps. Check the final route before crediting persistent reasoning.

## Release boundary

The release archive SHA-256 is `853c7b0946adf7a18b101751e8af042f9ba476dbadb415abb169d0c431d85c55`. The runtime manifest verifies inference sources and weights. The package manifest covers the complete release. The diagrams describe the promoted baseline only. Candidate builds require independent validation, replay and an explicit promotion decision.
