use domain::new_user;
use infrastructure::InMemoryUserRepository;
use std::env;
use std::io::{self, Read, Write};
use std::net::{TcpListener, TcpStream};
use std::process::ExitCode;
use std::thread;
use std::time::Duration;
use usecase::RegisterUserUseCase;

const READ_TIMEOUT: Duration = Duration::from_secs(5);
const MAX_REQUEST_BYTES: usize = 8 * 1024;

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
                thread::spawn(move || {
                    if let Err(err) = handle_connection(stream, route) {
                        eprintln!("connection handling failed: {err}");
                    }
                });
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
    stream.set_read_timeout(Some(READ_TIMEOUT))?;
    let request = match read_request(&mut stream) {
        Ok(request) => request,
        Err(err) if matches!(err.kind(), io::ErrorKind::TimedOut | io::ErrorKind::WouldBlock) => {
            let response = http_response(
                "408 Request Timeout",
                "text/plain; charset=utf-8",
                "request timeout\n",
            );
            stream.write_all(response.as_bytes())?;
            return stream.flush();
        }
        Err(err) => return Err(err),
    };
    let response = build_response(&request, registration_route);
    stream.write_all(response.as_bytes())?;
    stream.flush()
}

fn read_request(reader: &mut impl Read) -> io::Result<String> {
    let mut request = Vec::new();
    let mut buffer = [0_u8; 512];

    loop {
        let read_len = reader.read(&mut buffer)?;
        if read_len == 0 {
            break;
        }

        let remaining = MAX_REQUEST_BYTES.saturating_sub(request.len());
        if remaining == 0 {
            break;
        }

        let copy_len = read_len.min(remaining);
        request.extend_from_slice(&buffer[..copy_len]);

        if let Some(header_end) = find_header_end(&request) {
            request.truncate(header_end);
            break;
        }

        if request.len() >= MAX_REQUEST_BYTES {
            break;
        }
    }

    Ok(String::from_utf8_lossy(&request).into_owned())
}

// Detects CRLF header terminator only (RFC 7230 §3). LF-only clients are not supported.
fn find_header_end(request: &[u8]) -> Option<usize> {
    request.windows(4).position(|window| window == b"\r\n\r\n").map(|position| position + 4)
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
    use super::{
        MAX_REQUEST_BYTES, build_response, find_header_end, parse_request_line, read_request,
        server_addr_from_port,
    };
    use std::io::Cursor;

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

    #[test]
    fn test_read_request_reads_until_header_terminator() {
        let mut reader =
            Cursor::new(b"GET /health HTTP/1.1\r\nHost: localhost\r\n\r\nignored body");

        let request = read_request(&mut reader).unwrap();

        assert!(request.ends_with("\r\n\r\n"));
        assert!(!request.contains("ignored body"));
    }

    #[test]
    fn test_read_request_caps_buffer_when_headers_do_not_terminate() {
        let payload = vec![b'a'; MAX_REQUEST_BYTES + 128];
        let mut reader = Cursor::new(payload);

        let request = read_request(&mut reader).unwrap();

        assert_eq!(request.len(), MAX_REQUEST_BYTES);
    }

    #[test]
    fn test_find_header_end_returns_end_of_header_bytes() {
        let request = b"GET / HTTP/1.1\r\nHost: localhost\r\n\r\nbody";

        assert_eq!(find_header_end(request), Some(35));
    }
}
