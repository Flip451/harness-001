# Rust Style Guide

## Formatting

`rustfmt` を使う（`rustfmt.toml` で設定）：

```toml
edition = "2024"
style_edition = "2024"
max_width = 100
use_small_heuristics = "Max"
```

## Naming Conventions

| Item | Convention | Example |
|------|-----------|---------|
| Types, Traits, Enums | `PascalCase` | `UserRepository`, `DomainError` |
| Functions, Methods | `snake_case` | `find_by_email`, `register_user` |
| Variables | `snake_case` | `user_id`, `created_at` |
| Constants | `SCREAMING_SNAKE_CASE` | `MAX_RETRY_COUNT` |
| Modules, Crates | `snake_case` | `user_domain`, `postgres_adapter` |
| Lifetimes | `'a` or meaningful | `'a`, `'input`, `'static` |

## Module Organization

Use `docs/architecture-rules.json` as the source of truth for actual workspace member paths and dependency direction.

Default layered layout example:

```
apps/
├── api/
│   └── src/lib.rs
└── server/
    └── src/main.rs
libs/
├── domain/
│   └── src/lib.rs
├── usecase/
│   └── src/lib.rs
└── infrastructure/
    └── src/lib.rs
```

Different root directories are allowed as long as workspace member paths, dependency rules, and docs stay synchronized.

## Error Types

Use `thiserror` for all error types：

```rust
use thiserror::Error;

#[derive(Debug, Error)]
pub enum DomainError {
    #[error("Invalid email format")]
    InvalidEmail,

    #[error("User not found: {id}")]
    UserNotFound { id: String },

    #[error("Database error: {0}")]
    Database(#[from] sqlx::Error),
}
```

## Documentation

All public items must have `///` comments：

```rust
/// Registers a new user with the given email.
///
/// # Errors
///
/// - `DomainError::InvalidEmail` if the email format is invalid
/// - `DomainError::Database` if the database operation fails
///
/// # Examples
///
/// ```rust
/// let user = register_user("alice@example.com").await?;
/// ```
pub async fn register_user(email: &str) -> Result<User, DomainError> {
    // ...
}
```

## Trait Design

> **Note**: The async examples below apply when an async runtime (e.g., tokio) is chosen.
> Confirm `track/tech-stack.md` runtime decision before adopting `async_trait`.

```rust
use async_trait::async_trait;

/// Port: defines the contract for user persistence.
#[async_trait]
pub trait UserRepository: Send + Sync {
    async fn save(&self, user: &User) -> Result<(), DomainError>;
    async fn find_by_id(&self, id: UserId) -> Result<Option<User>, DomainError>;
}
```

## Import Organization

rustfmt で import を整列し、標準ライブラリ・外部クレート・ローカルクレートを読みやすく整理する。
`rustfmt.toml` には `rustfmt --print-config default` ベースの full catalog を置き、
stable `rustfmt 1.8.0` で warning になる `group_imports` /
`imports_granularity` はコメントで候補値を保持する：

```rust
use std::sync::Arc;

use axum::{Json, Router};
use sqlx::PgPool;
use uuid::Uuid;

use crate::domain::{User, UserRepository};
use crate::errors::AppError;
```

## Anti-patterns to Avoid

```rust
// ❌ unwrap() in production code
let user = find_user(id).unwrap();

// ✅ Use ? operator
let user = find_user(id).await?;

// ❌ String as domain ID
fn find_user(id: String) {}

// ✅ Newtype wrapper
fn find_user(id: UserId) {}

// ❌ Silent error swallowing
let _ = something().await;

// ✅ Explicit handling
something().await.map_err(|e| tracing::error!("Failed: {e}"))?;
```
