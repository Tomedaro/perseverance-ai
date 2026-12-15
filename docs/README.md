# AI documentation details

This directory contains current architecture assessment, schema/module inventories, product-design notes, ADRs, and historical audit records.

Start with the top-level canonical docs:

- [Current state](../CURRENT_STATE.md)
- [Safety model](../SAFETY_MODEL.md)
- [Architecture](../ARCHITECTURE.md)
- [Protocols](../PROTOCOLS.md)
- [Modules](../MODULES.md)
- [Operations](../OPERATIONS.md)
- [Roadmap](../ROADMAP.md)
- [Extension model](../EXTENSION_MODEL.md)

## Current review and inventory documents

- [Architecture findings](./ARCHITECTURE_FINDINGS.md)
- [Review inventory](./REVIEW_INVENTORY.md)
- [Module review register](./MODULE_REVIEW_REGISTER.md)
- [Schema registry](./SCHEMA_REGISTRY.md)
- [Refactor backlog](./REFACTOR_BACKLOG.md)
- [Task-initiation contracts](./TASK_INITIATION_CONTRACTS.md)

## Product intelligence and design notes

- [Product intelligence findings](./PRODUCT_INTELLIGENCE_FINDINGS.md)
- [Personal model and learning loop](./PERSONAL_MODEL_AND_LEARNING_LOOP.md)
- [Goals and commitments](./GOALS_AND_COMMITMENTS.md)
- [Attention and recovery policy](./ATTENTION_AND_RECOVERY_POLICY.md)
- [Interaction design and controls](./INTERACTION_DESIGN_AND_CONTROLS.md)
- [Product evaluation plan](./PRODUCT_EVALUATION_PLAN.md)
- [Quality scenarios](./QUALITY_SCENARIOS.md)
- [Research to requirements matrix](./RESEARCH_TO_REQUIREMENTS_MATRIX.md)
- [User journeys](./USER_JOURNEYS.md)
- [Voice and relationship model](./VOICE_AND_RELATIONSHIP_MODEL.md)
- [Policy and configuration lifecycle](./POLICY_AND_CONFIGURATION_LIFECYCLE.md)
- [Future capabilities and modularity](./FUTURE_CAPABILITIES_AND_MODULARITY.md)

## Design proposals

The 2026-12-12 experience and interface redesign. It is a proposal, not implemented behaviour, and is adopted unit by unit through [ADR 0011](./adr/0011-navigation-before-outcome.md):

- [Experience and interface](./design/2026-12-12/Perseverance-UX-UI.md)
- [Technical design and build units](./design/2026-12-12/Perseverance-Engineering.md)
- [Evidence and design precedents](./design/2026-12-12/Perseverance-Research.md)

The 2026-12-15 home panel direction ([ADR 0013](./adr/0013-quickshell-home.md)): a [disposable Quickshell prototype](./design/2026-12-15/home-prototype.qml) with sample data, used to choose the Amber Cathode look, phosphor recency, milestones and loose ends. Run it with `quickshell -p` and `PV_VT323` set to a VT323 font file.

## Historical transition records

These explain how the current documentation set was created. They are not current implementation plans:

- [Documentation restructure plan](./DOC_RESTRUCTURE_PLAN.md)
- [Docs transition manifest](./DOCS_TRANSITION_MANIFEST.md)

## Decisions

ADRs live in [adr/](./adr/). The current first-loop direction is [ADR 0008 - Laptop-first task-initiation kernel](./adr/0008-laptop-task-initiation-kernel.md). Remaining non-blocking implementation selections live in [workflow/OPEN_QUESTIONS.md](../workflow/OPEN_QUESTIONS.md) and should become ADRs or durable decisions only when they materially change architecture or safety.
