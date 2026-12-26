"""CEMM Sapiens. The public text reader includes an English adapter."""
from .facade import Sapiens
from .decision import Decision
from .classroom import Classroom
from .perception import Detection, Tracker, grid_detections
from .inference import Answer, ChoiceAnswer, ChoiceEvidence
from .dynamics import Dynamics
from .concepts import Concepts
from .nucleus import (BeliefKernel, EntityHypothesis, EventHypothesis,
                      StateFluent, Epistemic, Evidence, FactorRanker,
                      GrammarMemory, LearningController, LearningSignal,
                      LearningTransaction, OperatorAlternative, RelationSchema,
                      Mention, GoalHypothesis, WorldDelta, Interpretation,
                      QueryPlan, QueryResult, PartialObservation, SemanticFrame,
                      ContentFrameLink, AspectLink, InventoryFluent,
                      CausalLink, ConditionalRule, QuantityFluent, NumericTransition,
                      CollectionHypothesis, PerspectiveLink, PathStep,
                      OrdinalConstraint, RoleConstraint, EventBoundary)
from .schema_algebra import (SchemaAlgebra, SchemaAtom, SchemaTerm,
                             SchemaTrial, SchemaEstimate, SchemaProjection,
                             port, literal)
from .relational import (RelationalCognition, RelationSignature,
                         AnalogyHypothesis, FigurativeHypothesis, Constraint,
                         ConstraintProblem, ConstraintSolution,
                         SimulationBranch)

__version__ = "1.5.0a22"
