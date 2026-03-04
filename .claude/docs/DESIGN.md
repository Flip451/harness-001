# Project Design Document

> **TEMPLATE STUB** — Fill in the `{...}` placeholders during the first `/track:plan` run.
> This document tracks architecture decisions made during development.
> Updated by `/track:plan` workflow and specialist capability consultations.
> All entries in English for cross-provider compatibility.

## Overview

{Describe the project in 1-3 paragraphs: purpose, scope, technical goals}

## Architecture

```
{Architecture diagram}
Example (Hexagonal Architecture):

┌─────────────────────────────────────────────────────────┐
│  apps/server (Composition Root / main.rs)               │
│    ↓ injects                                            │
│  apps/api (Axum handlers / Web Adapters)                │
│    ↓ depends on                                         │
│  libs/usecase (Application Services / Use Cases)        │
│    ↓ depends on (via traits)                            │
│  libs/domain (Domain Model / Ports as Traits)           │
│    ↑ implements                                         │
│  libs/infra (Infrastructure Adapters / SQLx, etc.)      │
└─────────────────────────────────────────────────────────┘
```

## Module Structure

| Crate/Module | Role | Key Types |
|--------------|------|-----------|
| `domain` | Domain logic, Ports | {types} |
| `usecase` | Application services | {types} |
| `infra` | Infrastructure adapters | {types} |
| `api` | HTTP handlers | {types} |
| `server` | Composition Root | `main()` |

## Agent Roles

| Agent / Capability | Role |
|-------|------|
| Claude Code (main) | 全体統括、ユーザー対話 |
| `planner` / `reviewer` / `debugger` | Rust 設計・レビュー・デバッグ |
| `researcher` / `multimodal_reader` | クレート調査・コードベース分析・外部資料読取 |

補足: どの provider が各 capability を担当するかは `.claude/agent-profiles.json` を参照する。

## Key Design Decisions

| Decision | Rationale | Alternatives Considered | Date |
|----------|-----------|------------------------|------|
| {Decision} | {Why} | {What else was considered} | {YYYY-MM-DD} |

## Crate Selection

| Crate | Version | Role | Notes |
|-------|---------|------|-------|
| {crate} | {ver} | {role} | {notes} |

## Open Questions

- [ ] {Unresolved architectural question}

## Changelog

| Date | Changes |
|------|---------|
| {YYYY-MM-DD} | Initial design |
