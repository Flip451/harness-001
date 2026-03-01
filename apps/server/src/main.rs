use domain::new_user;
use infrastructure::InMemoryUserRepository;
use std::process::ExitCode;
use usecase::RegisterUserUseCase;

fn main() -> ExitCode {
    let repo = InMemoryUserRepository::new();
    let usecase = RegisterUserUseCase::new(repo);
    let route = api::route_registration(&usecase);
    if route != "register_user" {
        eprintln!("stub: route registration should succeed");
        return ExitCode::FAILURE;
    }

    let user = match new_user("user-1") {
        Ok(user) => user,
        Err(err) => {
            eprintln!("stub: failed to create user: {err}");
            return ExitCode::FAILURE;
        }
    };

    if let Err(err) = usecase.execute(user) {
        eprintln!("stub: user registration should succeed: {err}");
        return ExitCode::FAILURE;
    }

    ExitCode::SUCCESS
}
