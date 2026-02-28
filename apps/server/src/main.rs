use domain::new_user;
use infrastructure::InMemoryUserRepository;
use usecase::RegisterUserUseCase;

fn main() {
    let repo = InMemoryUserRepository::new();
    let usecase = RegisterUserUseCase::new(repo);
    let _route = api::route_registration(&usecase);

    if let Ok(user) = new_user("user-1") {
        let _ = usecase.execute(user);
    }
}
