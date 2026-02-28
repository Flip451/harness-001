use domain::new_user;
use infrastructure::InMemoryUserRepository;
use usecase::RegisterUserUseCase;

fn main() {
    let repo = InMemoryUserRepository::new();
    let usecase = RegisterUserUseCase::new(repo);
    let route = api::route_registration(&usecase);
    assert_eq!(route, "register_user", "stub: route registration should succeed");

    if let Ok(user) = new_user("user-1") {
        usecase.execute(user).expect("stub: user registration should succeed");
    }
}
