# Testing Rules (Rust)

## Core Principles

- **TDD推奨**: テストを先に書く（Red → Green → Refactor）
- **カバレッジ目標**: 新規コード 80% 以上
- **テスト速度**: ユニットテストは高速（< 50ms/test）

## Test Structure

### モジュール内テスト（Unit Tests）

```rust
#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_email_with_valid_format_succeeds() {
        let result = Email::new("alice@example.com");
        assert!(result.is_ok());
    }

    #[test]
    fn test_email_with_missing_at_sign_returns_error() {
        let result = Email::new("not-an-email");
        assert!(matches!(result, Err(DomainError::InvalidEmail)));
    }
}
```

### 統合テスト（tests/ ディレクトリ）

```rust
// tests/user_integration.rs
#[tokio::test]
async fn test_register_user_flow() {
    let repo = MockUserRepository::new();
    let use_case = RegisterUserUseCase::new(Arc::new(repo));
    let result = use_case.execute(RegisterUserCommand {
        email: "alice@example.com".to_string(),
    }).await;
    assert!(result.is_ok());
}
```

### Naming Convention

```
test_{target}_{condition}_{expected_result}
例:
- test_email_with_valid_format_succeeds
- test_email_with_missing_at_sign_returns_invalid_email_error
```

## Mocking

`mockall` クレートを使う：

```rust
use mockall::automock;

#[automock]
#[async_trait]
pub trait UserRepository: Send + Sync {
    async fn find_by_email(&self, email: &Email) -> Result<Option<User>, DomainError>;
}
```

## Commands

```bash
cargo test                      # 標準テスト
cargo nextest run               # nextest（高速、並列）
cargo nextest run test_name     # 特定テスト
cargo test --doc                # ドキュメントテスト
cargo llvm-cov --html           # カバレッジ（HTML レポート）
cargo test -- --nocapture       # テスト出力表示
```

## Checklist

- [ ] ハッピーパスのテストがある
- [ ] エラーケース（Err variant）のテストがある
- [ ] テストは独立している（実行順序に依存しない）
- [ ] 外部依存（DB, API）はモックされている
- [ ] `unwrap()` はテスト内でのみ使用
- [ ] テスト名が意図を明確に説明している
