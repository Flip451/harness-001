pub fn route_registration<T>(usecase: &T) -> &'static str {
    let _ = usecase;
    "register_user"
}
