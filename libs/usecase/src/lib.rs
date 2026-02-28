use domain::{DomainError, User, UserRepository};

pub struct RegisterUserUseCase<R: UserRepository> {
    repo: R,
}

impl<R: UserRepository> RegisterUserUseCase<R> {
    pub fn new(repo: R) -> Self {
        Self { repo }
    }

    pub fn execute(&self, user: User) -> Result<(), DomainError> {
        self.repo.save(&user)
    }
}
