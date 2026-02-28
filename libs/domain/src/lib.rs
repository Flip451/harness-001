use thiserror::Error;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct User {
    pub id: String,
}

#[derive(Debug, Error, PartialEq, Eq)]
pub enum DomainError {
    #[error("invalid user id")]
    InvalidUserId,
    #[error("internal error")]
    Internal,
}

/// Persists domain users.
///
/// # Errors
/// Returns a [`DomainError`] when the repository cannot persist `user`.
pub trait UserRepository: Send + Sync {
    fn save(&self, user: &User) -> Result<(), DomainError>;
}

/// Creates a user with the given ID.
///
/// # Errors
/// Returns [`DomainError::InvalidUserId`] if `id` is blank or whitespace-only.
pub fn new_user(id: &str) -> Result<User, DomainError> {
    if id.trim().is_empty() {
        return Err(DomainError::InvalidUserId);
    }
    Ok(User { id: id.to_owned() })
}
