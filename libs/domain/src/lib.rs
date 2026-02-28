use thiserror::Error;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct User {
    pub id: String,
}

#[derive(Debug, Error, PartialEq, Eq)]
pub enum DomainError {
    #[error("invalid user id")]
    InvalidUserId,
}

pub trait UserRepository: Send + Sync {
    fn save(&self, user: &User) -> Result<(), DomainError>;
}

pub fn new_user(id: &str) -> Result<User, DomainError> {
    if id.trim().is_empty() {
        return Err(DomainError::InvalidUserId);
    }
    Ok(User { id: id.to_owned() })
}
