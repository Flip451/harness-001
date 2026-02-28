# Project Design Document

> **TEMPLATE STUB** — Fill in the `{...}` placeholders during the first `/startproject` run.
> This document tracks architecture decisions made during development.
> Updated by `/startproject` workflow and Codex consultations.
> All entries in English for Codex/Gemini compatibility.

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

| Agent | Role |
|-------|------|
| Claude Code (main) | 全体統括、ユーザー対話 |
| Codex CLI | Rust 設計・複雑なコード・デバッグ |
| Gemini CLI | クレート調査・コードベース分析 |

## Key Design Decisions

| Decision | Rationale | Alternatives Considered | Date |
|----------|-----------|------------------------|------|
| {Decision} | {Why} | {What else was considered} | {YYYY-MM-DD} |

## Crate Selection

| Crate | Version | Role | Notes |
|-------|---------|------|-------|
| tokio | 1.x | Async runtime | full features |
| {crate} | {ver} | {role} | {notes} |

## Open Questions

- [ ] {Unresolved architectural question}

## Changelog

| Date | Changes |
|------|---------|
| {YYYY-MM-DD} | Initial design |
