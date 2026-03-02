use domain::new_user;
use infrastructure::InMemoryUserRepository;
use std::env;
use std::io::{self, Read, Write};
use std::net::{TcpListener, TcpStream};
use std::process::ExitCode;
use usecase::RegisterUserUseCase;

fn main() -> ExitCode {
    let repo = InMemoryUserRepository::new();
    let usecase = RegisterUserUseCase::new(repo);
    let route = api::route_registration(&usecase);

    let user = match new_user("user-1") {
        Ok(user) => user,
        Err(err) => {
            eprintln!("failed to create bootstrap user: {err}");
            return ExitCode::FAILURE;
        }
    };

    if let Err(err) = usecase.execute(user) {
        eprintln!("failed to register bootstrap user: {err}");
        return ExitCode::FAILURE;
    }

    let addr = server_addr();
    let listener = match TcpListener::bind(&addr) {
        Ok(listener) => listener,
        Err(err) => {
            eprintln!("failed to bind {addr}: {err}");
            return ExitCode::FAILURE;
        }
    };

    eprintln!("server listening on http://{addr}");
    for stream in listener.incoming() {
        match stream {
            Ok(stream) => {
                if let Err(err) = handle_connection(stream, route) {
                    eprintln!("connection handling failed: {err}");
                }
            }
            Err(err) => eprintln!("incoming connection failed: {err}"),
        }
    }

    ExitCode::SUCCESS
}

fn server_addr() -> String {
    server_addr_from_port(env::var("PORT").ok().as_deref())
}

fn server_addr_from_port(port: Option<&str>) -> String {
    let port = port.unwrap_or("8080");
    format!("0.0.0.0:{port}")
}

fn handle_connection(mut stream: TcpStream, registration_route: &str) -> io::Result<()> {
    let mut buffer = [0_u8; 1024];
    let read_len = stream.read(&mut buffer)?;
    let request = String::from_utf8_lossy(&buffer[..read_len]);
    let response = build_response(&request, registration_route);
    stream.write_all(response.as_bytes())?;
    stream.flush()
}

fn build_response(request: &str, registration_route: &str) -> String {
    match parse_request_line(request) {
        Some(("GET", "/health")) => http_response("200 OK", "text/plain; charset=utf-8", "ok\n"),
        Some(("GET", "/")) => http_response(
            "200 OK",
            "text/plain; charset=utf-8",
            &format!("server running\nregistration route: {registration_route}\n"),
        ),
        Some(_) => http_response("404 Not Found", "text/plain; charset=utf-8", "not found\n"),
        None => http_response("400 Bad Request", "text/plain; charset=utf-8", "bad request\n"),
    }
}

fn parse_request_line(request: &str) -> Option<(&str, &str)> {
    let line = request.lines().next()?;
    let mut parts = line.split_whitespace();
    let method = parts.next()?;
    let path = parts.next()?;
    Some((method, path))
}

fn http_response(status: &str, content_type: &str, body: &str) -> String {
    format!(
        "HTTP/1.1 {status}\r\nContent-Type: {content_type}\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}",
        body.len()
    )
}

#[cfg(test)]
mod tests {
    use super::{build_response, parse_request_line, server_addr_from_port};

    #[test]
    fn test_parse_request_line_extracts_method_and_path() {
        let request = "GET /health HTTP/1.1\r\nHost: localhost\r\n\r\n";
        assert_eq!(parse_request_line(request), Some(("GET", "/health")));
    }

    #[test]
    fn test_build_response_returns_health_check_body() {
        let response = build_response("GET /health HTTP/1.1\r\n\r\n", "/register");
        assert!(response.starts_with("HTTP/1.1 200 OK\r\n"));
        assert!(response.ends_with("ok\n"));
    }

    #[test]
    fn test_build_response_returns_root_description() {
        let response = build_response("GET / HTTP/1.1\r\n\r\n", "/register");
        assert!(response.contains("registration route: /register\n"));
    }

    #[test]
    fn test_build_response_rejects_unknown_path() {
        let response = build_response("GET /missing HTTP/1.1\r\n\r\n", "/register");
        assert!(response.starts_with("HTTP/1.1 404 Not Found\r\n"));
    }

    #[test]
    fn test_server_addr_uses_default_port() {
        assert_eq!(server_addr_from_port(None), "0.0.0.0:8080");
    }

    #[test]
    fn test_server_addr_uses_env_port_when_present() {
        assert_eq!(server_addr_from_port(Some("9090")), "0.0.0.0:9090");
    }
}
